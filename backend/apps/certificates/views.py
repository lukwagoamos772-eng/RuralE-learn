from django.http import HttpResponse
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import error_response
from apps.system.services import get_setting
from apps.users.models import Role

from .models import Certificate
from .services import render_pdf


class CertificateSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    student_name = serializers.CharField(source="student.full_name", read_only=True)

    class Meta:
        model = Certificate
        fields = ["id", "certificate_id", "course", "course_title", "student", "student_name", "issued_at"]


class CertificateViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = CertificateSerializer
    filterset_fields = ["course", "student"]

    def get_queryset(self):
        qs = Certificate.objects.select_related("student", "course")
        user = self.request.user
        if user.role == Role.ADMIN:
            return qs
        if user.role == Role.STUDENT:
            return qs.filter(student=user)
        if user.role == Role.PARENT:
            return qs.filter(student__parent_links__parent=user)
        return qs.filter(course__teacher=user)

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        cert = self.get_object()
        resp = HttpResponse(render_pdf(cert), content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="certificate-{cert.certificate_id}.pdf"'
        return resp


class VerifyCertificateView(APIView):
    """Public verification: exposes only authenticity facts, never private student data."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request, certificate_id):
        cert = Certificate.objects.select_related("student", "course").filter(certificate_id=certificate_id.upper()).first()
        if not cert:
            return error_response("Certificate not found.", 404)
        return Response({"valid": True, "certificate_id": cert.certificate_id, "student_name": cert.student.full_name, "course": cert.course.title,
                         "completion_date": cert.issued_at.date().isoformat(), "institution": get_setting("institution_name")})
