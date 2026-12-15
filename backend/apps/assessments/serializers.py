from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.core.validators import file_extension, validate_upload
from apps.courses.models import Course

from .models import Assignment, Question, Quiz, QuizAnswer, QuizAttempt, Submission


class AssignmentSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    my_submission = serializers.SerializerMethodField()
    submission_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Assignment
        fields = ["id", "course", "course_title", "module", "lesson", "title", "description", "instructions", "due_date", "max_marks",
                  "allowed_extensions", "max_file_mb", "allow_resubmission", "allow_late", "is_required", "is_published", "my_submission",
                  "submission_count", "created_at"]
        read_only_fields = ["created_at"]

    def get_my_submission(self, obj):
        s = self.context.get("my_submissions", {}).get(obj.pk)
        if not s:
            return None
        marks = f"{s.marks:.2f}" if s.marks is not None else None
        return {"id": s.id, "status": s.status, "marks": marks, "feedback": s.feedback if s.status != "SUBMITTED" else "", "submitted_at": s.submitted_at}

    def validate_allowed_extensions(self, value):
        exts = [e.strip().lower().lstrip(".") for e in value.split(",") if e.strip()]
        from apps.core.validators import KIND_EXTENSIONS

        bad = [e for e in exts if e not in KIND_EXTENSIONS["OTHER"] or e in {"mp4", "webm"}]
        if bad or not exts:
            raise serializers.ValidationError(f"Unsupported extensions: {', '.join(bad) or 'none given'}.")
        return ",".join(exts)


class SubmissionSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    assignment_title = serializers.CharField(source="assignment.title", read_only=True)
    max_marks = serializers.DecimalField(source="assignment.max_marks", max_digits=6, decimal_places=2, read_only=True)
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Submission
        fields = ["id", "assignment", "assignment_title", "student", "student_name", "text_answer", "file_url", "status", "submitted_at", "marks",
                  "max_marks", "feedback", "graded_at"]
        read_only_fields = fields

    def get_file_url(self, obj):
        return f"/files/submissions/{obj.pk}/" if obj.file else None


class SubmitSerializer(serializers.Serializer):
    file = serializers.FileField(required=False)
    text_answer = serializers.CharField(required=False, allow_blank=True, max_length=20000)

    def validate(self, attrs):
        a: Assignment = self.context["assignment"]
        if not attrs.get("file") and not attrs.get("text_answer"):
            raise serializers.ValidationError("Provide a file or a text answer.")
        if attrs.get("file"):
            try:
                validate_upload(attrs["file"], set(a.allowed_extensions.split(",")), a.max_file_mb * 1024 * 1024)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({"file": exc.messages})
        return attrs


class GradeSerializer(serializers.Serializer):
    marks = serializers.DecimalField(max_digits=6, decimal_places=2, min_value=0)
    feedback = serializers.CharField(required=False, allow_blank=True, max_length=5000)


class QuestionSerializer(serializers.ModelSerializer):
    """Teacher/admin view, includes the answer key."""

    class Meta:
        model = Question
        fields = ["id", "quiz", "bank_course", "text", "qtype", "options", "correct_answer", "marks", "explanation", "order"]

    def validate(self, attrs):
        inst = self.instance
        get = lambda k, d=None: attrs.get(k, getattr(inst, k, d) if inst else d)  # noqa: E731
        qtype, options, correct = get("qtype"), get("options", []), str(get("correct_answer", "")).strip()
        if not get("quiz") and not get("bank_course"):
            raise serializers.ValidationError("A question must belong to a quiz or to a course question bank.")
        if not correct:
            raise serializers.ValidationError({"correct_answer": ["Correct answer is required."]})
        if qtype == Question.Type.MCQ:
            if not isinstance(options, list) or len([o for o in options if str(o).strip()]) < 2:
                raise serializers.ValidationError({"options": ["Provide at least two options."]})
            if correct not in [str(o) for o in options]:
                raise serializers.ValidationError({"correct_answer": ["Correct answer must match one of the options."]})
        elif qtype == Question.Type.TF:
            if correct.lower() not in ("true", "false"):
                raise serializers.ValidationError({"correct_answer": ["Use 'true' or 'false'."]})
            attrs["options"], attrs["correct_answer"] = ["True", "False"], correct.lower()
        return attrs


class StudentQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = ["id", "text", "qtype", "options", "marks"]


class QuizSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    question_total = serializers.IntegerField(read_only=True, default=0)
    attempts_used = serializers.SerializerMethodField()
    best_percentage = serializers.SerializerMethodField()

    class Meta:
        model = Quiz
        fields = ["id", "course", "course_title", "lesson", "title", "description", "time_limit_minutes", "max_attempts", "pass_percentage",
                  "shuffle_questions", "question_count", "show_results_immediately", "show_correct_answers", "available_from", "available_until",
                  "is_required", "is_published", "question_total", "attempts_used", "best_percentage", "created_at"]
        read_only_fields = ["created_at"]

    def get_attempts_used(self, obj):
        return self.context.get("attempt_stats", {}).get(obj.pk, (0, None))[0]

    def get_best_percentage(self, obj):
        return self.context.get("attempt_stats", {}).get(obj.pk, (0, None))[1]


class AttemptSerializer(serializers.ModelSerializer):
    quiz_title = serializers.CharField(source="quiz.title", read_only=True)
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    grade = serializers.SerializerMethodField()
    visible = serializers.SerializerMethodField()

    class Meta:
        model = QuizAttempt
        fields = ["id", "quiz", "quiz_title", "student", "student_name", "attempt_number", "started_at", "submitted_at", "score", "max_score",
                  "percentage", "passed", "time_taken_seconds", "grade", "visible"]

    def _show(self, obj) -> bool:
        user = self.context["request"].user
        return user.role != "STUDENT" or obj.quiz.show_results_immediately

    def get_visible(self, obj) -> bool:
        return self._show(obj)

    def get_grade(self, obj):
        from apps.system.services import letter_grade

        return letter_grade(obj.percentage) if obj.submitted_at and self._show(obj) else None

    def to_representation(self, obj):
        data = super().to_representation(obj)
        if not self._show(obj):
            for key in ("score", "max_score", "percentage", "passed"):
                data[key] = None
        return data


class AnswerReviewSerializer(serializers.ModelSerializer):
    text = serializers.CharField(source="question.text")
    options = serializers.JSONField(source="question.options")
    correct_answer = serializers.SerializerMethodField()
    explanation = serializers.SerializerMethodField()

    class Meta:
        model = QuizAnswer
        fields = ["question", "text", "options", "answer", "is_correct", "marks_awarded", "correct_answer", "explanation"]

    def _reveal(self, obj) -> bool:
        user = self.context["request"].user
        quiz = obj.attempt.quiz
        return user.role != "STUDENT" or (quiz.show_results_immediately and quiz.show_correct_answers)

    def get_correct_answer(self, obj):
        return obj.question.correct_answer if self._reveal(obj) else None

    def get_explanation(self, obj):
        return obj.question.explanation if self._reveal(obj) else None
