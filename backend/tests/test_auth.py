from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.users.models import User

from .base import PW, Base


class AuthTests(Base):
    def test_register_login_logout_and_role_redirect(self):
        c = APIClient()
        r = c.post("/api/v1/auth/register/", {"email": "new@t.local", "password": PW, "first_name": "New", "last_name": "User", "role": "STUDENT"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["redirect"], "/student/dashboard/")
        self.assertTrue(User.objects.get(email="new@t.local").check_password(PW))
        r = c.post("/api/v1/auth/login/", {"identifier": "NEW@t.local", "password": PW}, format="json")
        self.assertEqual(r.status_code, 200)
        refresh = r.json()["tokens"]["refresh"]
        self.assertEqual(c.post("/api/v1/auth/logout/", {"refresh": refresh}, format="json").status_code, 200)
        self.assertEqual(c.post("/api/v1/auth/refresh/", {"refresh": refresh}, format="json").status_code, 401)
        self.assertTrue(AuditLog.objects.filter(action="login").exists())

    def test_cannot_self_register_as_admin_or_teacher(self):
        r = APIClient().post("/api/v1/auth/register/", {"email": "x@t.local", "password": PW, "first_name": "X", "last_name": "Y", "role": "ADMIN"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(r.json()["success"])

    def test_bad_login_and_lockout(self):
        c = APIClient()
        for _ in range(5):
            self.assertEqual(c.post("/api/v1/auth/login/", {"identifier": "stud1", "password": "wrong"}, format="json").status_code, 401)
        self.assertEqual(c.post("/api/v1/auth/login/", {"identifier": "stud1", "password": PW}, format="json").status_code, 429)

    def test_password_reset_does_not_reveal_accounts(self):
        c = APIClient()
        a = c.post("/api/v1/auth/forgot-password/", {"email": "stud1@t.local"}, format="json")
        b = c.post("/api/v1/auth/forgot-password/", {"email": "nobody@t.local"}, format="json")
        self.assertEqual(a.json(), b.json())

    def test_role_pages_enforced_server_side(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get("/student/dashboard/").status_code, 200)
        self.assertEqual(self.client.get("/admin/dashboard/").status_code, 403)
        self.assertEqual(self.client.get("/teacher/dashboard/").status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get("/student/dashboard/").status_code, 302)

    def test_admin_endpoints_forbidden_for_students(self):
        c = self.as_user(self.student)
        self.assertEqual(c.get("/api/v1/users/").status_code, 403)
        self.assertEqual(c.get("/api/v1/audit-logs/").status_code, 403)
        self.assertEqual(c.get("/api/v1/system/health/").status_code, 403)
        self.assertEqual(APIClient().get("/api/v1/users/").status_code, 401)

    def test_error_format(self):
        r = self.as_user(self.student).get("/api/v1/users/")
        self.assertEqual(set(r.json()), {"success", "message", "errors"})
