from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit.services import record
from apps.community.services import notify
from apps.core.permissions import IsStudent, IsTeacherOrAdmin
from apps.courses.access import manages_course
from apps.courses.models import Course, Enrollment
from apps.gamification.services import award_points
from apps.users.models import Role, User

from . import services
from .models import Assignment, Question, Quiz, QuizAttempt, Submission
from .serializers import (AnswerReviewSerializer, AssignmentSerializer, AttemptSerializer, GradeSerializer, QuestionSerializer, QuizSerializer,
                          StudentQuestionSerializer, SubmissionSerializer, SubmitSerializer)


def enrolled_course_ids(user):
    return Enrollment.objects.filter(student=user).exclude(status="DROPPED").values_list("course_id", flat=True)


class CourseScopedMixin:
    """Role-based queryset scoping: admin all, teacher own courses, student enrolled+published."""

    def scope(self, qs, course_field="course"):
        user = self.request.user
        if user.role == Role.ADMIN:
            return qs
        if user.role == Role.TEACHER:
            return qs.filter(**{f"{course_field}__teacher": user})
        if user.role == Role.STUDENT:
            return qs.filter(**{f"{course_field}__in": enrolled_course_ids(user)})
        return qs.none()

    def check_owner(self, course):
        if not manages_course(self.request.user, course):
            raise PermissionDenied("You can only manage your own courses.")


class AssignmentViewSet(CourseScopedMixin, viewsets.ModelViewSet):
    serializer_class = AssignmentSerializer
    filterset_fields = ["course", "is_published"]
    search_fields = ["title"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        if self.action == "submit":
            return [IsStudent()]
        return [IsTeacherOrAdmin()]

    def get_queryset(self):
        qs = self.scope(Assignment.objects.select_related("course").annotate(submission_count=Count("submissions")))
        if self.request.user.role == Role.STUDENT:
            qs = qs.filter(is_published=True)
        return qs

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if self.request.user.role == Role.STUDENT:
            ctx["my_submissions"] = {s.assignment_id: s for s in Submission.objects.filter(student=self.request.user)}
        return ctx

    def perform_create(self, serializer):
        self.check_owner(serializer.validated_data["course"])
        serializer.save(created_by=self.request.user)
        record(self.request, "assignment_create", f"assignment:{serializer.instance.pk}")

    def perform_update(self, serializer):
        self.check_owner(serializer.instance.course)
        serializer.save()

    def perform_destroy(self, instance):
        self.check_owner(instance.course)
        instance.delete()

    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, JSONParser])
    @transaction.atomic
    def submit(self, request, pk=None):
        assignment = self.get_object()
        serializer = SubmitSerializer(data=request.data, context={"assignment": assignment})
        serializer.is_valid(raise_exception=True)
        if assignment.due_date and timezone.now() > assignment.due_date and not assignment.allow_late:
            raise ValidationError("The deadline for this assignment has passed.")
        existing = Submission.objects.select_for_update().filter(assignment=assignment, student=request.user).first()
        if existing and not assignment.allow_resubmission and existing.status != Submission.Status.RETURNED:
            raise ValidationError("Resubmission is not allowed for this assignment.")
        if existing and existing.status == Submission.Status.GRADED:
            raise ValidationError("This submission was already graded.")
        submission = existing or Submission(assignment=assignment, student=request.user)
        data = serializer.validated_data
        if data.get("file"):
            if submission.file:
                submission.file.delete(save=False)
            submission.file = data["file"]
        submission.text_answer = data.get("text_answer", submission.text_answer)
        submission.status = Submission.Status.SUBMITTED
        submission.save()
        award_points(request.user, "assignment_submit", f"assignment:{assignment.pk}")
        from apps.courses.services import refresh_for

        refresh_for(request.user, assignment.course)
        if assignment.course.teacher:
            notify(assignment.course.teacher, "SUBMISSION", "New submission", f"{request.user.full_name} submitted {assignment.title}.", "/teacher/assignments/")
        return Response(SubmissionSerializer(submission).data, status=status.HTTP_201_CREATED)


class SubmissionViewSet(CourseScopedMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = SubmissionSerializer
    filterset_fields = ["assignment", "status", "student"]
    search_fields = ["student__first_name", "student__last_name", "assignment__title"]

    def get_permissions(self):
        return [IsTeacherOrAdmin()] if self.action in ("grade", "return_submission") else [IsAuthenticated()]

    def get_queryset(self):
        qs = Submission.objects.select_related("assignment__course", "student")
        user = self.request.user
        if user.role == Role.STUDENT:
            return qs.filter(student=user)
        return self.scope(qs, "assignment__course")

    @action(detail=True, methods=["post"])
    def grade(self, request, pk=None):
        submission = self.get_object()
        serializer = GradeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        marks = serializer.validated_data["marks"]
        if marks > submission.assignment.max_marks:
            raise ValidationError({"marks": [f"Marks cannot exceed {submission.assignment.max_marks}."]})
        submission.marks, submission.feedback = marks, serializer.validated_data.get("feedback", "")
        submission.status, submission.graded_by, submission.graded_at = Submission.Status.GRADED, request.user, timezone.now()
        submission.save()
        notify(submission.student, "ASSIGNMENT_GRADED", "Assignment graded", f"{submission.assignment.title}: {marks}/{submission.assignment.max_marks}", "/student/assignments/")
        record(request, "assignment_grade", f"submission:{submission.pk}", {"marks": str(marks)})
        return Response(SubmissionSerializer(submission).data)

    @action(detail=True, methods=["post"], url_path="return")
    def return_submission(self, request, pk=None):
        submission = self.get_object()
        submission.status = Submission.Status.RETURNED
        submission.feedback = str(request.data.get("feedback", submission.feedback))[:5000]
        submission.save()
        notify(submission.student, "ASSIGNMENT_GRADED", "Assignment returned", f"{submission.assignment.title} was returned for revision.", "/student/assignments/")
        return Response(SubmissionSerializer(submission).data)


class QuizViewSet(CourseScopedMixin, viewsets.ModelViewSet):
    serializer_class = QuizSerializer
    filterset_fields = ["course", "is_published"]
    search_fields = ["title"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        if self.action == "start":
            return [IsStudent()]
        return [IsTeacherOrAdmin()]

    def get_queryset(self):
        qs = self.scope(Quiz.objects.select_related("course").annotate(question_total=Count("questions")))
        if self.request.user.role == Role.STUDENT:
            qs = qs.filter(is_published=True)
        return qs

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if self.request.user.role == Role.STUDENT:
            rows = QuizAttempt.objects.filter(student=self.request.user, submitted_at__isnull=False).values("quiz").annotate(n=Count("id"), best=Max("percentage"))
            ctx["attempt_stats"] = {r["quiz"]: (r["n"], r["best"]) for r in rows}
        return ctx

    def perform_create(self, serializer):
        self.check_owner(serializer.validated_data["course"])
        serializer.save(created_by=self.request.user)
        record(self.request, "quiz_create", f"quiz:{serializer.instance.pk}")
        if serializer.instance.is_published:
            self._announce(serializer.instance)

    def perform_update(self, serializer):
        self.check_owner(serializer.instance.course)
        was_published = serializer.instance.is_published
        serializer.save()
        if serializer.instance.is_published and not was_published:
            self._announce(serializer.instance)

    @staticmethod
    def _announce(quiz):
        for student in User.objects.filter(enrollments__course=quiz.course, enrollments__status="ACTIVE").distinct():
            notify(student, "QUIZ_AVAILABLE", "New quiz available", f"{quiz.title} ({quiz.course.title})", "/student/quizzes/")

    def perform_destroy(self, instance):
        self.check_owner(instance.course)
        instance.delete()

    @action(detail=True, methods=["get"])
    def questions(self, request, pk=None):
        quiz = self.get_object()
        self.check_owner(quiz.course)
        return Response(QuestionSerializer(quiz.questions.all(), many=True).data)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        quiz = self.get_object()
        attempt = services.start_attempt(quiz, request.user)
        questions = {q.id: q for q in Question.objects.filter(id__in=attempt.question_ids)}
        ordered = [questions[i] for i in attempt.question_ids if i in questions]
        return Response({"attempt": attempt.id, "started_at": attempt.started_at, "time_limit_minutes": quiz.time_limit_minutes,
                         "questions": StudentQuestionSerializer(ordered, many=True).data})


class QuestionViewSet(viewsets.ModelViewSet):
    serializer_class = QuestionSerializer
    permission_classes = [IsTeacherOrAdmin]
    filterset_fields = ["quiz", "bank_course", "qtype"]
    search_fields = ["text"]

    def get_queryset(self):
        qs = Question.objects.select_related("quiz__course", "bank_course")
        if self.request.query_params.get("quiz__isnull") == "true":
            qs = qs.filter(quiz__isnull=True)
        user = self.request.user
        if user.role == Role.ADMIN:
            return qs
        return qs.filter(Q(quiz__course__teacher=user) | Q(bank_course__teacher=user))

    def _course(self, validated):
        quiz, bank = validated.get("quiz"), validated.get("bank_course")
        return quiz.course if quiz else bank

    def perform_create(self, serializer):
        if not manages_course(self.request.user, self._course(serializer.validated_data)):
            raise PermissionDenied("You can only add questions to your own courses.")
        serializer.save()

    def perform_update(self, serializer):
        inst = serializer.instance
        if not manages_course(self.request.user, inst.quiz.course if inst.quiz else inst.bank_course):
            raise PermissionDenied()
        serializer.save()

    @action(detail=True, methods=["post"], url_path="copy-to-quiz")
    def copy_to_quiz(self, request, pk=None):
        question = self.get_object()
        quiz = Quiz.objects.filter(pk=request.data.get("quiz")).select_related("course").first()
        if not quiz or not manages_course(request.user, quiz.course):
            raise ValidationError("Quiz not found.")
        question.pk, question.quiz, question.bank_course = None, quiz, None
        question.save()
        return Response(QuestionSerializer(question).data, status=status.HTTP_201_CREATED)


class AttemptViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = AttemptSerializer
    filterset_fields = ["quiz", "student", "passed"]

    def get_permissions(self):
        return [IsStudent()] if self.action == "submit" else [IsAuthenticated()]

    def get_queryset(self):
        qs = QuizAttempt.objects.select_related("quiz__course", "student")
        user = self.request.user
        if user.role == Role.STUDENT:
            return qs.filter(student=user)
        if user.role == Role.TEACHER:
            return qs.filter(quiz__course__teacher=user)
        return qs if user.role == Role.ADMIN else qs.none()

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        attempt = services.submit_attempt(self.get_object(), request.data.get("answers", {}))
        return Response(AttemptSerializer(attempt, context={"request": request}).data)

    @action(detail=True, methods=["get"])
    def review(self, request, pk=None):
        attempt = self.get_object()
        if not attempt.submitted_at:
            raise ValidationError("Attempt not submitted yet.")
        if request.user.role == Role.STUDENT and not attempt.quiz.show_results_immediately:
            raise PermissionDenied("Results are not available yet.")
        answers = attempt.answers.select_related("question", "attempt__quiz")
        return Response(AnswerReviewSerializer(answers, many=True, context={"request": request}).data)
