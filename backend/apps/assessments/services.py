"""Quiz lifecycle and automatic grading."""
import random
import re

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Question, Quiz, QuizAnswer, QuizAttempt

GRACE_SECONDS = 30


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip()).casefold()


def is_correct(question: Question, given) -> bool:
    given = _norm(given)
    if not given:
        return False
    if question.qtype == Question.Type.SHORT:
        return given in {_norm(a) for a in question.correct_answer.split("|") if a.strip()}
    return given == _norm(question.correct_answer)


def check_available(quiz: Quiz) -> None:
    now = timezone.now()
    if not quiz.is_published:
        raise ValidationError("This quiz is not available.")
    if quiz.available_from and now < quiz.available_from:
        raise ValidationError("This quiz has not opened yet.")
    if quiz.available_until and now > quiz.available_until:
        raise ValidationError("This quiz has closed.")


def is_expired(attempt: QuizAttempt) -> bool:
    limit = attempt.quiz.time_limit_minutes
    return bool(limit and (timezone.now() - attempt.started_at).total_seconds() > limit * 60 + GRACE_SECONDS)


@transaction.atomic
def start_attempt(quiz: Quiz, student) -> QuizAttempt:
    check_available(quiz)
    open_attempt = QuizAttempt.objects.select_for_update().filter(quiz=quiz, student=student, submitted_at__isnull=True).first()
    if open_attempt:
        if not is_expired(open_attempt):
            return open_attempt
        finalize(open_attempt, {})  # time ran out with nothing submitted
    used = QuizAttempt.objects.filter(quiz=quiz, student=student).count()
    if quiz.max_attempts and used >= quiz.max_attempts:
        raise ValidationError("You have used all attempts for this quiz.")
    questions = list(quiz.questions.all())
    if not questions:
        raise ValidationError("This quiz has no questions yet.")
    if quiz.shuffle_questions:
        random.shuffle(questions)
    if quiz.question_count:
        questions = questions[: quiz.question_count]
    return QuizAttempt.objects.create(quiz=quiz, student=student, attempt_number=used + 1, question_ids=[q.id for q in questions])


def finalize(attempt: QuizAttempt, answers: dict) -> QuizAttempt:
    questions = {q.id: q for q in Question.objects.filter(id__in=attempt.question_ids)}
    rows, score, maximum = [], 0, 0
    for qid in attempt.question_ids:
        q = questions.get(qid)
        if q is None:
            continue
        given = str(answers.get(str(qid), answers.get(qid, "")) or "")[:2000]
        ok = is_correct(q, given)
        awarded = q.marks if ok else 0
        score += awarded
        maximum += q.marks
        rows.append(QuizAnswer(attempt=attempt, question=q, answer=given, is_correct=ok, marks_awarded=awarded))
    QuizAnswer.objects.bulk_create(rows)
    now = timezone.now()
    attempt.score, attempt.max_score = score, maximum
    attempt.percentage = round(100 * score / maximum, 2) if maximum else 0.0
    attempt.passed = attempt.percentage >= attempt.quiz.pass_percentage
    attempt.submitted_at = now
    attempt.time_taken_seconds = int((now - attempt.started_at).total_seconds())
    attempt.save()
    return attempt


@transaction.atomic
def submit_attempt(attempt: QuizAttempt, answers: dict) -> QuizAttempt:
    attempt = QuizAttempt.objects.select_for_update().select_related("quiz", "student").get(pk=attempt.pk)
    if attempt.submitted_at:
        raise ValidationError("This attempt was already submitted.")
    if not isinstance(answers, dict):
        raise ValidationError("answers must be an object mapping question ids to answers.")
    late = is_expired(attempt)
    attempt = finalize(attempt, {} if late else answers)
    transaction.on_commit(lambda: _after_submit(attempt.pk))
    return attempt


def _after_submit(attempt_id: int) -> None:
    from apps.community.services import notify
    from apps.courses.services import refresh_for
    from apps.gamification.services import award_points

    attempt = QuizAttempt.objects.select_related("quiz__course", "student").get(pk=attempt_id)
    if attempt.passed:
        award_points(attempt.student, "quiz_pass", f"quiz-pass:{attempt.quiz_id}")
    notify(attempt.student, "QUIZ_RESULT", "Quiz result", f"{attempt.quiz.title}: {attempt.percentage}%", "/student/quizzes/")
    refresh_for(attempt.student, attempt.quiz.course)
