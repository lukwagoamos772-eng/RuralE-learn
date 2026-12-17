from datetime import timedelta
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from apps.community.models import Notification
from apps.courses.models import LessonProgress
from apps.system.models import SystemSetting

from .base import Base


class SearchTests(Base):
    def test_search_is_permission_scoped(self):
        self.enroll()
        r = self.as_user(self.student).get("/api/v1/search/", {"q": "variables"}).json()
        self.assertEqual(len(r["lessons"]), 1)
        outsider = self.as_user(self.student2).get("/api/v1/search/", {"q": "variables"}).json()
        self.assertEqual(outsider["lessons"], [])
        anon = self.client.get("/api/v1/search/", {"q": "algebra"}).json()
        self.assertEqual(len(anon["courses"]), 1)
        self.assertEqual(anon["lessons"], [])
        self.assertEqual(anon["teachers"], [])

    def test_short_query_returns_empty(self):
        self.assertEqual(self.client.get("/api/v1/search/", {"q": "a"}).json()["courses"], [])


class NotificationTests(Base):
    def test_due_reminder_sent_once(self):
        self.enroll()
        self.assignment.due_date = timezone.now() + timedelta(hours=5)
        self.assignment.save()
        for _ in range(2):
            call_command("send_reminders", stdout=StringIO())
        self.assertEqual(Notification.objects.filter(user=self.student, kind="ASSIGNMENT_DUE").count(), 1)

    def test_quiz_published_notifies_enrolled_students(self):
        self.enroll()
        self.quiz.is_published = False
        self.quiz.save()
        r = self.as_user(self.teacher).patch(f"/api/v1/quizzes/{self.quiz.pk}/", {"is_published": True}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(Notification.objects.filter(user=self.student, kind="QUIZ_AVAILABLE").exists())

    def test_email_copy_requires_opt_in_and_admin_switch(self):
        from apps.community.services import notify

        notify(self.student, "ANNOUNCEMENT", "Hello", "Body")
        self.assertEqual(len(mail.outbox), 0)
        self.student.preferences = {"email_notifications": True}
        self.student.save()
        notify(self.student, "ANNOUNCEMENT", "Hello", "Body")
        self.assertEqual(len(mail.outbox), 0)
        SystemSetting.objects.create(key="notifications_email_enabled", value=True)
        notify(self.student, "ANNOUNCEMENT", "Hello", "Body")
        self.assertEqual(len(mail.outbox), 1)

    def test_alert_preferences_respected(self):
        from apps.community.services import notify

        self.student.preferences = {"quiz_alerts": False}
        self.student.save()
        self.assertIsNone(notify(self.student, "QUIZ_RESULT", "x", "y"))


class AnalyticsTests(Base):
    def test_learning_time_is_capped_and_weak_lessons_reported(self):
        self.enroll()
        c = self.as_user(self.student)
        c.post(f"/api/v1/lessons/{self.lesson.pk}/progress/", {"position": 10, "duration": 100, "watched": 100000}, format="json")
        self.assertEqual(LessonProgress.objects.get(student=self.student).time_spent_seconds, 120)
        dash = self.as_user(self.student).get("/api/v1/analytics/dashboard/").json()
        self.assertEqual(dash["learning_minutes"], 2)
        weak = self.as_user(self.teacher).get("/api/v1/analytics/dashboard/").json()["weak_lessons"]
        self.assertEqual(weak[0]["value"], 0.0)

    def test_attendance_bonus_every_fifth_session(self):
        from apps.gamification.models import PointEvent

        self.enroll()
        t = self.as_user(self.teacher)
        for day in range(5):
            r = t.post("/api/v1/attendance/sessions/", {"course": self.course.pk, "date": f"2026-02-0{day + 1}", "entries": [{"student": self.student.pk, "status": "PRESENT"}]}, format="json")
            self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(PointEvent.objects.filter(user=self.student, reason="attendance_streak").count(), 1)

    def test_absent_alert_reaches_parent(self):
        self.enroll()
        self.as_user(self.teacher).post("/api/v1/attendance/sessions/", {"course": self.course.pk, "date": "2026-02-09", "entries": [{"student": self.student.pk, "status": "ABSENT"}]}, format="json")
        self.assertTrue(Notification.objects.filter(user=self.parent, kind="ATTENDANCE").exists())

    def test_reports_respect_ownership(self):
        self.enroll()
        r = self.as_user(self.teacher2).get("/api/v1/reports/student_performance/").json()
        self.assertEqual(r["rows"], [])
        self.assertEqual(self.as_user(self.teacher).get("/api/v1/reports/usage/").status_code, 403)
        self.assertEqual(self.as_user(self.student).get("/api/v1/reports/quiz/").status_code, 403)
        csv = self.as_user(self.admin).get("/api/v1/reports/course_performance/", {"export": "csv"})
        self.assertEqual(csv["Content-Type"].split(";")[0], "text/csv")


class FeedbackTests(Base):
    def test_public_settings_has_no_mocked_testimonials(self):
        pub = self.client.get("/api/v1/system/public/").json()
        self.assertNotIn("testimonials", pub)

    def test_roles_submit_auto_appreciate_and_admin_controls_bias(self):
        # Student, teacher, and parent can submit real feedback; admin cannot submit as a reviewer
        r_stu = self.as_user(self.student).post("/api/v1/feedback/", {"rating": 5, "message": "Offline lessons work smoothly on our school LAN."}, format="json")
        self.assertEqual(r_stu.status_code, 201, r_stu.content)
        self.assertIn("Thank you", r_stu.json()["appreciation_note"])
        self.assertTrue(Notification.objects.filter(user=self.student, kind="FEEDBACK_THANKS").exists())

        r_par = self.as_user(self.parent).post("/api/v1/feedback/", {"rating": 4, "message": "Helpful progress tracking for my child."}, format="json")
        self.assertEqual(r_par.status_code, 201, r_par.content)

        r_tea = self.as_user(self.teacher).post("/api/v1/feedback/", {"rating": 2, "message": "Unfairly biased rant against everyone here."}, format="json")
        self.assertEqual(r_tea.status_code, 201, r_tea.content)

        self.assertEqual(self.as_user(self.admin).post("/api/v1/feedback/", {"rating": 5, "message": "Admin test feedback text."}, format="json").status_code, 403)

        # Public homepage endpoint shows real published feedback and filters by role
        pub = self.client.get("/api/v1/feedback/public/").json()
        self.assertEqual(pub["count"], 3)
        self.assertEqual(len(pub["results"]), 3)
        self.assertNotIn("email", pub["results"][0])
        self.assertEqual(self.client.get("/api/v1/feedback/public/", {"role": "PARENT"}).json()["count"], 1)

        # Non-admins cannot remove or see others' private moderation list
        tea_fb_id = r_tea.json()["id"]
        self.assertEqual(self.as_user(self.student).get("/api/v1/feedback/").json()["count"], 1)
        self.assertEqual(self.as_user(self.student).post(f"/api/v1/feedback/{tea_fb_id}/remove/", {"reason": "x"}, format="json").status_code, 403)

        # Admin removes biased feedback -> disappears from public homepage
        rem = self.as_user(self.admin).post(f"/api/v1/feedback/{tea_fb_id}/remove/", {"reason": "Biased content"}, format="json")
        self.assertEqual(rem.status_code, 200, rem.content)
        self.assertEqual(rem.json()["status"], "REMOVED")
        pub_after = self.client.get("/api/v1/feedback/public/").json()
        self.assertEqual(pub_after["count"], 2)
        self.assertTrue(all(row["id"] != tea_fb_id for row in pub_after["results"]))

        # Admin can restore it back
        res = self.as_user(self.admin).post(f"/api/v1/feedback/{tea_fb_id}/restore/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.client.get("/api/v1/feedback/public/").json()["count"], 3)


class DailyAIQuizTests(Base):
    def test_daily_quiz_meta_generate_and_submit_with_mocked_ollama(self):
        import json
        from unittest.mock import patch

        from apps.academics.models import SchoolClass
        from apps.gamification.models import PointEvent

        klass = SchoolClass.objects.create(name="Form 2", academic_year="2026")
        klass.students.add(self.student)

        fake_questions = {
            "questions": [
                {"text": "What is 2 + 2?", "qtype": "MCQ", "options": ["3", "4", "5", "6"], "correct_answer": "4", "explanation": "Two plus two equals four."},
                {"text": "A variable holds a value.", "qtype": "TF", "options": ["True", "False"], "correct_answer": "true", "explanation": "Variables store values."},
                {"text": "What is 5 x 3?", "qtype": "MCQ", "options": ["10", "15", "20", "25"], "correct_answer": "15", "explanation": "5 times 3 is 15."},
                {"text": "Solve x + 1 = 4.", "qtype": "MCQ", "options": ["2", "3", "4", "5"], "correct_answer": "3", "explanation": "4 - 1 = 3."},
                {"text": "Zero is greater than ten.", "qtype": "TF", "options": ["True", "False"], "correct_answer": "false", "explanation": "Zero is less than ten."},
            ]
        }

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps({"choices": [{"message": {"content": json.dumps(fake_questions)}}]}).encode()

        # Meta lists courses, departments, and years for students; teachers are forbidden
        self.assertEqual(self.as_user(self.teacher).get("/api/v1/ai/daily-quiz/").status_code, 403)
        meta = self.as_user(self.student).get("/api/v1/ai/daily-quiz/")
        self.assertEqual(meta.status_code, 200)
        self.assertIn("2026", meta.json()["years"])
        self.assertEqual(meta.json()["departments"][0]["name"], "Math")

        with patch("urllib.request.urlopen", return_value=FakeResp()) as mock_open:
            gen = self.as_user(self.student).post(
                "/api/v1/ai/daily-quiz/generate/",
                {"course": self.course.pk, "subject": self.subject.pk, "academic_year": "2026"},
                format="json",
            )
            self.assertEqual(gen.status_code, 201, gen.content)
            self.assertTrue(mock_open.call_args.args[0].full_url.endswith("/v1/chat/completions"))

        data = gen.json()
        self.assertEqual(len(data["questions"]), 5)
        self.assertNotIn("correct_answer", data["questions"][0])

        # Re-requesting the same course/department/year today returns the cached challenge
        again = self.as_user(self.student).post(
            "/api/v1/ai/daily-quiz/generate/",
            {"course": self.course.pk, "subject": self.subject.pk, "academic_year": "2026"},
            format="json",
        )
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.json()["id"], data["id"])

        # Submit 4/5 correct answers
        answers = {"1": "4", "2": "true", "3": "15", "4": "3", "5": "true"}
        sub = self.as_user(self.student).post(f"/api/v1/ai/daily-quiz/{data['id']}/submit/", {"answers": answers}, format="json")
        self.assertEqual(sub.status_code, 200, sub.content)
        res = sub.json()
        self.assertEqual((res["score"], res["max_score"], res["percentage"], res["streak"]), (4, 5, 80.0, 1))
        self.assertIn("correct_answer", res["questions"][0])
        self.assertEqual(PointEvent.objects.filter(user=self.student, reason="daily_quiz_challenge").count(), 1)


class VercelStaticAndFallbackTests(Base):
    def test_direct_and_legacy_ui_assets_served(self):
        self.assertEqual(self.client.get("/css/variables.css").status_code, 200)
        self.assertEqual(self.client.get("/ui/css/variables.css").status_code, 200)

    def test_backend_only_missing_frontend_dir_graceful_responses(self):
        from django.test import Client, RequestFactory, override_settings
        from apps.core import views as core_views

        with override_settings(FRONTEND_DIR="/nonexistent_frontend_dir"):
            c = Client(raise_request_exception=False)
            root = c.get("/")
            self.assertEqual(root.status_code, 200)
            self.assertEqual(root.json()["status"], "ok")

            missing = c.get("/nonexistent-page/")
            self.assertEqual(missing.status_code, 404)

            req = RequestFactory().get("/forbidden-page/")
            self.assertEqual(core_views.forbidden(req).status_code, 403)
            self.assertEqual(core_views.server_error(req).status_code, 500)

        with override_settings(FRONTEND_DIR="/nonexistent_frontend_dir", SITE_URL="https://e-rurallearn.vercel.app", ALLOWED_HOSTS=[".vercel.app", "testserver"]):
            c = Client(raise_request_exception=False)
            redir = c.get("/student/dashboard/", HTTP_HOST="elearningplatform-tawny.vercel.app")
            self.assertEqual(redir.status_code, 302)
            self.assertEqual(redir["Location"], "https://e-rurallearn.vercel.app/student/dashboard/")
