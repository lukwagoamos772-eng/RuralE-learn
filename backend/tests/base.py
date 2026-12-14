from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient, APITestCase

from apps.academics.models import Subject
from apps.assessments.models import Assignment, Question, Quiz
from apps.courses.models import Course, Lesson, Module
from apps.users.models import ParentStudentLink, Role, User

PW = "Str0ng!Passw0rd"


class Base(APITestCase):
    def setUp(self):
        mk = lambda name, role: User.objects.create_user(username=name, email=f"{name}@t.local", password=PW, role=role, first_name=name.title(), last_name="T", email_verified=True)  # noqa: E731
        self.admin, self.teacher, self.teacher2 = mk("admin1", Role.ADMIN), mk("teach1", Role.TEACHER), mk("teach2", Role.TEACHER)
        self.student, self.student2, self.parent = mk("stud1", Role.STUDENT), mk("stud2", Role.STUDENT), mk("par1", Role.PARENT)
        ParentStudentLink.objects.create(parent=self.parent, student=self.student)
        self.subject = Subject.objects.create(name="Math", code="MAT")
        self.course = Course.objects.create(title="Algebra", subject=self.subject, teacher=self.teacher, status="PUBLISHED")
        self.module = Module.objects.create(course=self.course, title="M1", order=1)
        self.lesson = Lesson.objects.create(module=self.module, title="L1", body="Variables hold values.", order=1)
        self.quiz = Quiz.objects.create(course=self.course, title="Q1", is_published=True, max_attempts=2, pass_percentage=50, created_by=self.teacher)
        self.q1 = Question.objects.create(quiz=self.quiz, text="2+2?", qtype="MCQ", options=["3", "4"], correct_answer="4", marks=2)
        self.q2 = Question.objects.create(quiz=self.quiz, text="Sky is blue", qtype="TF", options=["True", "False"], correct_answer="true", marks=1)
        self.q3 = Question.objects.create(quiz=self.quiz, text="Capital of Uganda", qtype="SHORT", correct_answer="Kampala|kampala city", marks=1)
        self.assignment = Assignment.objects.create(course=self.course, title="A1", max_marks=20, created_by=self.teacher)

    def as_user(self, user):
        c = APIClient()
        c.force_authenticate(user)
        return c

    def enroll(self, user=None):
        return self.as_user(user or self.student).post(f"/api/v1/courses/{self.course.pk}/enroll/")

    @staticmethod
    def pdf(name="work.pdf"):
        return SimpleUploadedFile(name, b"%PDF-1.4\n%test file\n", content_type="application/pdf")
