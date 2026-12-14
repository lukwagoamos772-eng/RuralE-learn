from django.http import HttpResponse
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record
from apps.core.exceptions import error_response
from apps.users.models import Role

from . import services


class PublicStatsView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        return Response(services.public_stats())


class DashboardView(APIView):
    def get(self, request):
        user = request.user
        builders = {Role.STUDENT: services.student_dashboard, Role.TEACHER: services.teacher_dashboard, Role.PARENT: services.parent_dashboard}
        data = services.admin_dashboard() if user.role == Role.ADMIN else builders[user.role](user)
        return Response({"role": user.role, **data})


class ReportView(APIView):
    """GET /api/v1/reports/<kind>/?export=csv|html|pdf|json&course=ID&student=ID"""

    def get(self, request, kind):
        user = request.user
        if user.role not in (Role.ADMIN, Role.TEACHER):
            return error_response("Permission denied.", 403)
        try:
            title, headers, rows = services.report_rows(kind, user, request.query_params)
        except KeyError:
            return error_response("Unknown report.", 404)
        except PermissionError:
            return error_response("Permission denied.", 403)
        record(request, "report_generate", kind, {"export": request.query_params.get("export", "json")})
        export = request.query_params.get("export", "json")
        if export == "csv":
            resp = HttpResponse(services.to_csv(headers, rows), content_type="text/csv; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="{kind}.csv"'
            return resp
        if export == "html":
            return HttpResponse(services.to_html(title, headers, rows))
        if export == "pdf":
            resp = HttpResponse(services.to_pdf(title, headers, rows), content_type="application/pdf")
            resp["Content-Disposition"] = f'attachment; filename="{kind}.pdf"'
            return resp
        return Response({"title": title, "headers": headers, "rows": [[str(c) if not isinstance(c, (int, float)) else c for c in r] for r in rows]})
