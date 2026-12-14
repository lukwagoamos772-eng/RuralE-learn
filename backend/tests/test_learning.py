from django.test import override_settings

from apps.certificates.models import Certificate
from apps.courses.models import Enrollment, LessonProgress
from apps.gamification.models import PointEvent
from apps.assessments.models import QuizAttempt, Submission

from .base import Base


class LearningFlowTests(Base):
    def test_enroll_once_only(self):
        self.assertEqual(self.enroll().status_code, 201)
        self.assertEqual(self.enroll().status_code, 400)
        self.assertEqual(Enrollment.objects.filter(student=self.student).count(), 1)

    def test_unenrolled_student_cannot_open_content(self):
        c = self.as_user(self.student)
        self.assertEqual(c.get(f"/api/v1/courses/{self.course.pk}/content/").status_code, 403)
        self.assertEqual(c.get(f"/api/v1/lessons/{self.lesson.pk}/").status_code, 404)

    def test_lesson_completion_awards_points_once(self):
        self.enroll()
        c = self.as_user(self.student)
        for _ in range(2):
            self.assertEqual(c.post(f"/api/v1/lessons/{self.lesson.pk}/complete/").status_code, 200)
        self.assertEqual(PointEvent.objects.filter(user=self.student, reason="lesson_complete").count(), 1)
        self.assertTrue(LessonProgress.objects.get(student=self.student, lesson=self.lesson).completed)

    def test_quiz_grading_and_hidden_answers(self):
        self.enroll()
        c = self.as_user(self.student)
        start = c.post(f"/api/v1/quizzes/{self.quiz.pk}/start/").json()
        self.assertNotIn("correct_answer", start["questions"][0])
        answers = {str(self.q1.pk): "4", str(self.q2.pk): "true", str(self.q3.pk): "  kampala "}
        res = c.post(f"/api/v1/attempts/{start['attempt']}/submit/", {"answers": answers}, format="json").json()
        self.assertEqual((res["score"], res["max_score"], res["percentage"], res["passed"]), (4, 4, 100.0, True))
        self.assertEqual(c.post(f"/api/v1/attempts/{start['attempt']}/submit/", {"answers": answers}, format="json").status_code, 400)
        self.assertEqual(c.get(f"/api/v1/attempts/{start['attempt']}/review/").json()[0]["correct_answer"], None)

    def test_wrong_answers_fail_and_attempt_limit(self):
        self.enroll()
        c = self.as_user(self.student)
        for _ in range(2):
            a = c.post(f"/api/v1/quizzes/{self.quiz.pk}/start/").json()["attempt"]
            r = c.post(f"/api/v1/attempts/{a}/submit/", {"answers": {}}, format="json").json()
            self.assertEqual((r["score"], r["passed"]), (0, False))
        self.assertEqual(c.post(f"/api/v1/quizzes/{self.quiz.pk}/start/").status_code, 400)

    def test_assignment_submit_validation_grade_and_privacy(self):
        self.enroll()
        c = self.as_user(self.student)
        bad = self.pdf("evil.exe")
        self.assertEqual(c.post(f"/api/v1/assignments/{self.assignment.pk}/submit/", {"file": bad}, format="multipart").status_code, 400)
        fake = self.pdf("fake.pdf"); fake.seek(0)
        from django.core.files.uploadedfile import SimpleUploadedFile
        disguised = SimpleUploadedFile("note.pdf", b"MZ\x90\x00 not a pdf", content_type="application/pdf")
        self.assertEqual(c.post(f"/api/v1/assignments/{self.assignment.pk}/submit/", {"file": disguised}, format="multipart").status_code, 400)
        ok = c.post(f"/api/v1/assignments/{self.assignment.pk}/submit/", {"file": self.pdf()}, format="multipart")
        self.assertEqual(ok.status_code, 201, ok.content)
        sub = Submission.objects.get()
        self.assertNotEqual(sub.file.name.split("/")[-1], "work.pdf")  # storage name is generated, never the user's
        # another teacher cannot see or grade it
        t2 = self.as_user(self.teacher2)
        self.assertEqual(t2.post(f"/api/v1/submissions/{sub.pk}/grade/", {"marks": "10"}, format="json").status_code, 404)
        t = self.as_user(self.teacher)
        self.assertEqual(t.post(f"/api/v1/submissions/{sub.pk}/grade/", {"marks": "99"}, format="json").status_code, 400)
        self.assertEqual(t.post(f"/api/v1/submissions/{sub.pk}/grade/", {"marks": "15", "feedback": "Good"}, format="json").status_code, 200)
        mine = c.get("/api/v1/assignments/").json()["results"][0]["my_submission"]
        self.assertEqual((mine["status"], mine["marks"]), ("GRADED", "15.00"))
        # other student cannot read the file
        self.client.force_login(self.student2)
        self.assertEqual(self.client.get(f"/files/submissions/{sub.pk}/").status_code, 403)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(f"/files/submissions/{sub.pk}/").status_code, 200)

    def test_course_completion_issues_certificate_and_public_verification(self):
        self.enroll()
        c = self.as_user(self.student)
        c.post(f"/api/v1/lessons/{self.lesson.pk}/complete/")
        a = c.post(f"/api/v1/quizzes/{self.quiz.pk}/start/").json()
        with self.captureOnCommitCallbacks(execute=True):
            c.post(f"/api/v1/attempts/{a['attempt']}/submit/", {"answers": {str(self.q1.pk): "4", str(self.q2.pk): "true", str(self.q3.pk): "kampala"}}, format="json")
        c.post(f"/api/v1/assignments/{self.assignment.pk}/submit/", {"text_answer": "my work"}, format="multipart")
        e = Enrollment.objects.get()
        self.assertEqual((e.status, e.completion_percentage), ("COMPLETED", 100.0))
        cert = Certificate.objects.get()
        from rest_framework.test import APIClient
        pub = APIClient().get(f"/api/v1/certificates/verify/{cert.certificate_id}/")
        self.assertEqual(pub.status_code, 200)
        self.assertNotIn("email", pub.content.decode())
        self.assertEqual(c.get(f"/api/v1/certificates/{cert.pk}/pdf/").content[:4], b"%PDF")
        self.assertEqual(self.as_user(self.student2).get(f"/api/v1/certificates/{cert.pk}/pdf/").status_code, 404)

    def test_teacher_cannot_edit_other_teachers_course(self):
        t2 = self.as_user(self.teacher2)
        self.assertEqual(t2.patch(f"/api/v1/courses/{self.course.pk}/", {"title": "Hacked"}, format="json").status_code, 403)
        self.assertEqual(t2.post("/api/v1/modules/", {"course": self.course.pk, "title": "x", "order": 1}, format="json").status_code, 403)


class ParentPrivacyTests(Base):
    def test_parent_sees_only_linked_child(self):
        self.enroll()
        c = self.as_user(self.parent)
        self.assertEqual(len(c.get("/api/v1/parents/children/").json()["results"]), 1)
        self.assertEqual(c.get(f"/api/v1/parents/children/{self.student.pk}/overview/").status_code, 200)
        self.assertEqual(c.get(f"/api/v1/parents/children/{self.student2.pk}/overview/").status_code, 404)

    def test_student_cannot_see_others_attempts(self):
        self.enroll(); self.enroll(self.student2)
        a = self.as_user(self.student).post(f"/api/v1/quizzes/{self.quiz.pk}/start/").json()["attempt"]
        self.assertEqual(self.as_user(self.student2).get(f"/api/v1/attempts/{a}/").status_code, 404)
        self.assertEqual(QuizAttempt.objects.count(), 1)


class SecurityTests(Base):
    def test_upload_validator_rules(self):
        from django.core.exceptions import ValidationError
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps.core.validators import validate_upload
        validate_upload(self.pdf(), {"pdf"}, 1024)
        for name, data in [("a.php", b"<?php"), ("a.pdf", b"<html>"), ("a.pdf", b"")]:
            with self.assertRaises(ValidationError):
                validate_upload(SimpleUploadedFile(name, data), {"pdf"}, 1024)
        with self.assertRaises(ValidationError):
            validate_upload(self.pdf(), {"pdf"}, 5)

    def test_csp_and_nosniff_headers(self):
        r = self.client.get("/")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertIn("script-src 'self'", r["Content-Security-Policy"])

    def test_csv_formula_injection_neutralised(self):
        from apps.reports.services import to_csv
        self.assertIn("'=cmd", to_csv(["a"], [["=cmd"]]))

    def test_grading_scale_configurable(self):
        from apps.system.models import SystemSetting
        from apps.system.services import letter_grade
        self.assertEqual(letter_grade(85), "A")
        SystemSetting.objects.create(key="grading_scale", value=[{"letter": "P", "min": 40}, {"letter": "F", "min": 0}])
        self.assertEqual(letter_grade(85), "P")

    def test_ai_unavailable_is_graceful(self):
        self.enroll()
        with override_settings(OLLAMA_URL="http://127.0.0.1:9"):
            r = self.as_user(self.student).post("/api/v1/ai/ask/", {"course": self.course.pk, "question": "variables values"}, format="json")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["message"], "Local AI Study Companion is currently unavailable.")
        self.assertEqual(self.as_user(self.student2).post("/api/v1/ai/ask/", {"course": self.course.pk, "question": "x"}, format="json").status_code, 403)
