"""Create fictional demo data. Development only: refuses to run with DEBUG=False unless --force."""
import os
from datetime import timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.academics.models import SchoolClass, Subject, TimetableEntry
from apps.assessments.models import Assignment, Question, Quiz
from apps.community.models import Announcement, ForumCategory
from apps.courses.models import Course, Enrollment, Lesson, Module
from apps.library.models import LibraryResource
from apps.users.models import ParentStudentLink, Role, User

LESSONS = {
    "Mathematics": [("Fractions", "A fraction represents part of a whole. The numerator is the top number and the denominator is the bottom number."),
                    ("Percentages", "A percentage is a fraction out of one hundred. To find 25 percent of a number, divide by four.")],
    "Biology": [("Photosynthesis", "Photosynthesis is the process by which green plants use sunlight, water and carbon dioxide to make glucose and oxygen."),
                ("The Cell", "The cell is the basic unit of life. Plant cells have a cell wall and chloroplasts; animal cells do not.")],
    "ICT": [("What is a Computer?", "A computer is an electronic device that accepts input, processes data, stores it and produces output."),
            ("Safe Internet Use", "Use strong passwords, never share them, and think before clicking unknown links.")],
}


class Command(BaseCommand):
    help = "Seed fictional demo users, courses, quizzes, assignments and library items."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true")

    def handle(self, *args, **opts):
        if not settings.DEBUG and not opts["force"]:
            raise CommandError("Refusing to seed demo data when DEBUG is off. Use --force only on a throwaway system.")
        password = os.environ.get("DEMO_PASSWORD", "Demo@12345")

        def user(username, role, first, last):
            u, created = User.objects.get_or_create(username=username, defaults={"email": f"{username}@demo.rurallearn.local", "role": role,
                                                    "first_name": first, "last_name": last, "email_verified": True, "is_staff": role == Role.ADMIN})
            if created:
                u.set_password(password)
                u.save()
            return u

        admin = user("admin_demo", Role.ADMIN, "Alice", "Admin")
        teacher = user("teacher_demo", Role.TEACHER, "Tom", "Teacher")
        parent = user("parent_demo", Role.PARENT, "Patricia", "Parent")
        students = [user(f"student{i}", Role.STUDENT, n, "Learner") for i, n in enumerate(["Sara", "Joel", "Mary", "Ken"], 1)]
        for s in students[:2]:
            ParentStudentLink.objects.get_or_create(parent=parent, student=s)
        klass, _ = SchoolClass.objects.get_or_create(name="Form 1A", defaults={"academic_year": "2026", "class_teacher": teacher})
        klass.students.set(students)
        now = timezone.now()
        for name, lessons in LESSONS.items():
            subject, _ = Subject.objects.get_or_create(name=name, defaults={"code": name[:3].upper()})
            course, created = Course.objects.get_or_create(title=name, defaults={"subject": subject, "teacher": teacher, "status": Course.Status.PUBLISHED,
                                                           "description": f"Introductory {name} for secondary learners."})
            if created:
                module = Module.objects.create(course=course, title="Module 1", order=1)
                for i, (title, body) in enumerate(lessons, 1):
                    Lesson.objects.create(module=module, title=title, body=body, order=i, duration_minutes=15)
                quiz = Quiz.objects.create(course=course, title=f"{name} Quiz 1", time_limit_minutes=10, max_attempts=3, pass_percentage=50, is_published=True,
                                           show_correct_answers=True, created_by=teacher)
                Question.objects.create(quiz=quiz, text=f"{name} is part of the school curriculum.", qtype="TF", options=["True", "False"], correct_answer="true", order=1)
                Question.objects.create(quiz=quiz, text="Which is a strong password habit?", qtype="MCQ", options=["Share it", "Keep it private", "Write it on the desk"],
                                        correct_answer="Keep it private", order=2)
                Question.objects.create(quiz=quiz, text="Name the first lesson of this course.", qtype="SHORT", correct_answer=lessons[0][0], order=3)
                Assignment.objects.create(course=course, title=f"{name} Assignment 1", description="Write a short summary of what you learned.",
                                          due_date=now + timedelta(days=14), max_marks=20, created_by=teacher)
                Announcement.objects.create(author=teacher, course=course, title=f"Welcome to {name}", body="Please start with the first lesson.")
                TimetableEntry.objects.create(school_class=klass, course=course, teacher=teacher, room="Room 1", weekday=len(LESSONS) % 5, start_time="09:00", end_time="10:00")
            for s in students:
                Enrollment.objects.get_or_create(student=s, course=course)
            if not LibraryResource.objects.filter(title=f"{name} Study Guide").exists():
                item = LibraryResource(title=f"{name} Study Guide", category="NOTES", subject=subject, author="Demo Author", year=2026, uploaded_by=teacher)
                item.file.save("guide.txt", ContentFile(f"{name} study guide.\n" + "\n".join(f"{t}: {b}" for t, b in lessons)), save=True)
        Announcement.objects.get_or_create(author=admin, title="Welcome to RuralLearn", defaults={"body": "The learning platform is ready.", "audience": "ALL", "pinned": True})
        ForumCategory.objects.get_or_create(name="General", defaults={"description": "Open discussion"})
        self.stdout.write(self.style.SUCCESS(f"Demo data ready. Users: admin_demo, teacher_demo, parent_demo, student1..4. Demo password: {password}"))
