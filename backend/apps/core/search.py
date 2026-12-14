"""Global search across courses, lessons, library resources and teachers, limited to what the caller may see."""
from django.db.models import Q
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.courses.models import Course, Enrollment, Lesson
from apps.library.models import LibraryResource
from apps.users.models import Role, User

LIMIT = 8


class SearchView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        q = request.query_params.get("q", "").strip()
        if len(q) < 2:
            return Response({"query": q, "courses": [], "lessons": [], "library": [], "teachers": []})
        user = request.user
        authed = user.is_authenticated
        courses = Course.objects.filter(Q(title__icontains=q) | Q(description__icontains=q))
        lessons = Lesson.objects.filter(Q(title__icontains=q) | Q(body__icontains=q), is_published=True)
        if not authed:
            courses, lessons = courses.filter(status="PUBLISHED"), lessons.none()
        elif user.role == Role.ADMIN:
            lessons = Lesson.objects.filter(Q(title__icontains=q) | Q(body__icontains=q))
        elif user.role == Role.TEACHER:
            courses = courses.filter(Q(teacher=user) | Q(status="PUBLISHED"))
            lessons = lessons.filter(module__course__teacher=user)
        else:
            enrolled = Enrollment.objects.filter(student=user).exclude(status="DROPPED").values("course_id") if user.role == Role.STUDENT else []
            courses = courses.filter(status="PUBLISHED")
            lessons = lessons.filter(module__course__in=enrolled) if user.role == Role.STUDENT else lessons.none()
        library = LibraryResource.objects.filter(Q(title__icontains=q) | Q(author__icontains=q) | Q(description__icontains=q)) if authed else LibraryResource.objects.none()
        teachers = User.objects.filter(role=Role.TEACHER, is_active=True).filter(Q(first_name__icontains=q) | Q(last_name__icontains=q)) if authed else User.objects.none()
        return Response({
            "query": q,
            "courses": [{"id": c.id, "title": c.title} for c in courses[:LIMIT]],
            "lessons": [{"id": l.id, "title": l.title, "course": l.module.course_id} for l in lessons.select_related("module")[:LIMIT]],
            "library": [{"id": r.id, "title": r.title, "category": r.category, "url": f"/files/library/{r.id}/"} for r in library[:LIMIT]],
            "teachers": [{"id": t.id, "name": t.full_name} for t in teachers[:LIMIT]],
        })
