import re

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.models import SchoolClass, Subject
from apps.audit.services import record
from apps.community.services import notify
from apps.core.exceptions import error_response
from apps.core.permissions import IsStudent, IsTeacherOrAdmin
from apps.courses.access import can_access_content, manages_course
from apps.courses.models import Course, Enrollment, LessonResource
from apps.gamification.services import award_points
from apps.system.services import get_setting

from . import services
from .models import AIConversation, DailyQuizChallenge, Transcript


class AskSerializer(serializers.Serializer):
    course = serializers.IntegerField()
    question = serializers.CharField(max_length=1000)


class AIStatusView(APIView):
    def get(self, request):
        info = services.ollama_status()
        info["enabled"] = bool(get_setting("ai_enabled"))
        info["message"] = "" if info["available"] and info["enabled"] else services.UNAVAILABLE
        return Response(info)


class AskView(APIView):
    def post(self, request):
        s = AskSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        course = Course.objects.filter(pk=s.validated_data["course"]).first()
        if course is None or not can_access_content(request.user, course):  # retrieval is limited to courses the user may open
            return error_response("You do not have access to this course.", 403)
        if not get_setting("ai_enabled"):
            return error_response(services.UNAVAILABLE, 503)
        passages = services.retrieve(course, s.validated_data["question"])
        if not passages:
            answer = "I could not find anything about that in this course's materials."
        else:
            try:
                answer = services.ask_ollama(s.validated_data["question"], passages)
            except services.AIUnavailable:
                return error_response(services.UNAVAILABLE, 503)
        convo = AIConversation.objects.create(user=request.user, course=course, question=s.validated_data["question"], answer=answer,
                                              sources=sorted({src for src, _ in passages}))
        return Response({"id": convo.id, "answer": answer, "sources": convo.sources}, status=status.HTTP_200_OK)


class HistoryView(APIView):
    def get(self, request):
        rows = AIConversation.objects.filter(user=request.user, course_id=request.query_params.get("course") or None)[:30]
        return Response([{"id": r.id, "question": r.question, "answer": r.answer, "created_at": r.created_at} for r in rows])


def _resource_for(request, resource_id):
    res = LessonResource.objects.select_related("lesson__module__course").filter(pk=resource_id).first()
    if res is None or not can_access_content(request.user, res.lesson.module.course):
        return None
    return res


class TranscriptView(APIView):
    def get(self, request, resource_id):
        res = _resource_for(request, resource_id)
        if res is None:
            return error_response("Not found.", 404)
        t = Transcript.objects.filter(resource=res).first()
        if t is None:
            return Response({"status": None, "available": services.transcription_available(), "segments": []})
        return Response({"status": t.status, "language": t.language, "segments": t.segments if t.status == "COMPLETED" else [], "error": t.error,
                         "available": services.transcription_available()})


class TranscriptStartView(APIView):
    permission_classes = [IsTeacherOrAdmin]

    def post(self, request, resource_id):
        res = _resource_for(request, resource_id)
        if res is None or not manages_course(request.user, res.lesson.module.course):
            return error_response("Not found.", 404)
        if res.kind != "VIDEO":
            return error_response("Only video resources can be transcribed.", 400)
        if not services.transcription_available():
            return error_response("Transcription engine is not installed or is disabled. Install faster-whisper to enable it.", 503)
        services.queue_transcription(res)
        return Response({"status": "QUEUED"}, status=status.HTTP_202_ACCEPTED)


class TranscriptSearchView(APIView):
    def get(self, request, resource_id):
        res = _resource_for(request, resource_id)
        t = Transcript.objects.filter(resource=res, status="COMPLETED").first() if res else None
        if t is None:
            return error_response("No transcript available.", 404)
        q = request.query_params.get("q", "").strip().lower()
        hits = [s for s in t.segments if q and q in s["text"].lower()][:50]
        return Response({"query": q, "results": hits})


def _norm_ans(val) -> str:
    return re.sub(r"\s+", " ", str(val or "").strip()).casefold()


def _serialize_challenge(c: DailyQuizChallenge, streak: int | None = None) -> dict:
    done = c.completed_at is not None
    questions = []
    for q in c.questions or []:
        qid = str(q.get("id", ""))
        item = {"id": q.get("id"), "text": q.get("text"), "qtype": q.get("qtype"), "options": q.get("options", [])}
        if done:
            given = str((c.answers or {}).get(qid, "") or "")
            item["given_answer"] = given
            item["is_correct"] = _norm_ans(given) == _norm_ans(q.get("correct_answer"))
            item["correct_answer"] = q.get("correct_answer")
            item["explanation"] = q.get("explanation", "")
        questions.append(item)
    data = {
        "id": c.id,
        "course": c.course_id,
        "course_title": c.course.title if c.course else "General",
        "subject": c.subject_id,
        "department": c.department or (c.subject.name if c.subject else "General"),
        "academic_year": c.academic_year,
        "challenge_date": str(c.challenge_date),
        "model_name": c.model_name,
        "question_count": len(questions),
        "score": c.score if done else None,
        "max_score": c.max_score,
        "percentage": c.percentage if done else None,
        "points_awarded": c.points_awarded if done else 0,
        "completed_at": c.completed_at,
        "created_at": c.created_at,
        "questions": questions,
    }
    if streak is not None:
        data["streak"] = streak
    return data


def _daily_streak(student) -> int:
    dates = set(DailyQuizChallenge.objects.filter(student=student, completed_at__isnull=False).values_list("challenge_date", flat=True))
    if not dates:
        return 0
    cur = timezone.localdate()
    if cur not in dates:
        cur = cur - timezone.timedelta(days=1)
        if cur not in dates:
            return 0
    streak = 0
    while cur in dates:
        streak += 1
        cur = cur - timezone.timedelta(days=1)
    return streak


class DailyQuizGenerateSerializer(serializers.Serializer):
    course = serializers.IntegerField(required=False, allow_null=True)
    subject = serializers.IntegerField(required=False, allow_null=True)
    department = serializers.CharField(required=False, allow_blank=True, max_length=120)
    academic_year = serializers.CharField(required=False, allow_blank=True, max_length=30)


class DailyQuizMetaView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        info = services.ollama_status()
        enabled = bool(get_setting("ai_enabled"))
        enrolled_ids = set(Enrollment.objects.filter(student=request.user).exclude(status="DROPPED").values_list("course_id", flat=True))
        courses = Course.objects.filter(Q(status=Course.Status.PUBLISHED) | Q(pk__in=enrolled_ids)).select_related("subject").order_by("title")
        subjects = list(Subject.objects.order_by("name").values("id", "name", "code"))

        years = []
        for y in list(SchoolClass.objects.filter(students=request.user).values_list("academic_year", flat=True)) + [
            get_setting("academic_year"),
            *SchoolClass.objects.values_list("academic_year", flat=True),
            "Year 1", "Year 2", "Year 3", "Year 4",
            "Form 1", "Form 2", "Form 3", "Form 4",
            "Senior 1", "Senior 2", "Senior 3", "Senior 4", "Senior 5", "Senior 6",
        ]:
            val = str(y or "").strip()
            if val and val not in years:
                years.append(val)

        today = timezone.localdate()
        today_qs = DailyQuizChallenge.objects.filter(student=request.user, challenge_date=today).select_related("course", "subject")
        history_qs = DailyQuizChallenge.objects.filter(student=request.user, completed_at__isnull=False).select_related("course", "subject")[:10]
        return Response({
            "ai_available": bool(info["available"] and enabled),
            "ai_enabled": enabled,
            "model": info["model"],
            "provider": "Ollama (Free Local OpenAI API)",
            "today": str(today),
            "streak": _daily_streak(request.user),
            "completed_today": today_qs.filter(completed_at__isnull=False).count(),
            "courses": [{
                "id": c.id,
                "title": c.title,
                "subject": c.subject_id,
                "subject_name": c.subject.name if c.subject else "",
                "is_enrolled": c.id in enrolled_ids,
            } for c in courses],
            "departments": subjects,
            "years": years,
            "today_challenges": [_serialize_challenge(c) for c in today_qs],
            "history": [_serialize_challenge(c) for c in history_qs],
        })


class DailyQuizGenerateView(APIView):
    permission_classes = [IsStudent]

    def post(self, request):
        s = DailyQuizGenerateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        v = s.validated_data

        course = None
        if v.get("course"):
            course = Course.objects.select_related("subject").filter(pk=v["course"]).first()
            if course is None:
                return error_response("Selected course was not found.", 404)
            is_enrolled = Enrollment.objects.filter(student=request.user, course=course).exclude(status="DROPPED").exists()
            if course.status != Course.Status.PUBLISHED and not is_enrolled:
                return error_response("You do not have access to this course.", 403)

        subject = None
        if v.get("subject"):
            subject = Subject.objects.filter(pk=v["subject"]).first()
            if subject is None:
                return error_response("Selected department/subject was not found.", 404)
        elif course and course.subject:
            subject = course.subject

        department = str(v.get("department") or "").strip() or (subject.name if subject else "")
        if course is None and subject is None and not department:
            return error_response("Select a course or department/subject for your daily challenge.", 400)

        student_year = SchoolClass.objects.filter(students=request.user).exclude(academic_year="").values_list("academic_year", flat=True).first()
        academic_year = str(v.get("academic_year") or "").strip() or str(student_year or get_setting("academic_year") or "").strip()

        today = timezone.localdate()
        existing = DailyQuizChallenge.objects.filter(
            student=request.user,
            challenge_date=today,
            course=course,
            subject=subject,
            department=department,
            academic_year=academic_year,
        ).select_related("course", "subject").first()
        if existing is not None:
            return Response(_serialize_challenge(existing, streak=_daily_streak(request.user)), status=status.HTTP_200_OK)

        if not get_setting("ai_enabled"):
            return error_response(services.UNAVAILABLE, 503)

        try:
            questions, model_name = services.generate_daily_quiz_questions(
                course=course,
                department=department,
                academic_year=academic_year,
                seed_hint=str(today),
            )
        except services.AIUnavailable:
            return error_response("Local AI (Ollama) is currently unavailable. Please start Ollama to generate today's 5-question challenge.", 503)

        challenge = DailyQuizChallenge.objects.create(
            student=request.user,
            course=course,
            subject=subject,
            department=department,
            academic_year=academic_year,
            challenge_date=today,
            model_name=model_name,
            questions=questions,
            max_score=len(questions),
        )
        record(request, "daily_quiz_generate", f"daily-quiz:{challenge.pk}", {"course": course.pk if course else None, "department": department, "year": academic_year})
        return Response(_serialize_challenge(challenge, streak=_daily_streak(request.user)), status=status.HTTP_201_CREATED)


class DailyQuizSubmitView(APIView):
    permission_classes = [IsStudent]

    @transaction.atomic
    def post(self, request, pk):
        challenge = DailyQuizChallenge.objects.select_for_update().select_related("course", "subject").filter(pk=pk, student=request.user).first()
        if challenge is None:
            return error_response("Daily quiz challenge not found.", 404)
        if challenge.completed_at is not None:
            return error_response("This daily quiz challenge has already been submitted.", 400)
        answers = request.data.get("answers", {})
        if not isinstance(answers, dict):
            return error_response("answers must be an object mapping question ids to answers.", 400)

        stored_answers = {}
        score = 0
        questions = challenge.questions or []
        for q in questions:
            qid = str(q.get("id", ""))
            given = str(answers.get(qid, answers.get(q.get("id"), "")) or "")[:500]
            stored_answers[qid] = given
            if _norm_ans(given) and _norm_ans(given) == _norm_ans(q.get("correct_answer")):
                score += 1

        max_score = len(questions) or 5
        pct = round(100 * score / max_score, 2)
        pts = 10 + score * 2
        awarded = award_points(request.user, "daily_quiz_challenge", f"daily-quiz:{challenge.pk}", points=pts)

        challenge.answers = stored_answers
        challenge.score = score
        challenge.max_score = max_score
        challenge.percentage = pct
        challenge.points_awarded = pts if awarded else 0
        challenge.completed_at = timezone.now()
        challenge.save()

        label = challenge.course.title if challenge.course else (challenge.department or "General")
        notify(request.user, "QUIZ_RESULT", "Daily AI Quiz Challenge complete", f"{label}: {score}/{max_score} ({pct}%)", "/student/quizzes/")
        record(request, "daily_quiz_submit", f"daily-quiz:{challenge.pk}", {"score": score, "max_score": max_score})
        return Response(_serialize_challenge(challenge, streak=_daily_streak(request.user)), status=status.HTTP_200_OK)
