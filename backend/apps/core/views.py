"""Frontend page serving with server-side role routing, plus error handlers."""
import mimetypes
import os

from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.http import FileResponse, Http404, HttpResponse, HttpResponseRedirect, JsonResponse
from django.utils._os import safe_join
from django.views.decorators.http import require_GET

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("application/manifest+json", ".json")
TEXT_TYPES = ("text/", "application/json", "application/manifest", "image/svg", "text/javascript")
ROLE_PREFIX = {"ADMIN": "admin", "TEACHER": "teacher", "STUDENT": "student", "PARENT": "parent"}


def _read(rel: str, status: int = 200):
    try:
        full = safe_join(settings.FRONTEND_DIR, rel)
    except SuspiciousFileOperation:
        raise Http404
    if not os.path.isfile(full):
        raise Http404
    ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
    if ctype.startswith(TEXT_TYPES):
        with open(full, "rb") as fh:
            resp = HttpResponse(fh.read(), content_type=f"{ctype}; charset=utf-8", status=status)
    else:
        resp = FileResponse(open(full, "rb"), content_type=ctype, status=status)
    resp["Cache-Control"] = "no-cache" if settings.DEBUG or rel.endswith(".html") else "public, max-age=3600"
    return resp


@require_GET
def ui_file(request, path):
    return _read(path)


def asset_file(prefix: str):
    """Serve static frontend assets under direct top-level directories (css, js, assets)."""
    @require_GET
    def view(request, path):
        return _read(f"{prefix}/{path}")

    return view


def _read_or_fallback(rel: str, status: int, fallback: str):
    try:
        return _read(rel, status=status)
    except Http404:
        return HttpResponse(fallback, status=status)


@require_GET
def service_worker(request):
    resp = _read("service-worker.js")
    resp["Service-Worker-Allowed"] = "/"
    resp["Cache-Control"] = "no-cache"
    return resp


@require_GET
def manifest(request):
    return _read("manifest.json")


def _frontend_redirect_if_split(request):
    """If backend is deployed without frontend/ and SITE_URL points to another host, redirect browser pages there."""
    if os.path.isdir(settings.FRONTEND_DIR):
        return None
    site_url = getattr(settings, "SITE_URL", "").rstrip("/")
    if not site_url.startswith(("http://", "https://")):
        return None
    from urllib.parse import urlparse

    target_host = urlparse(site_url).netloc
    if target_host and target_host != request.get_host():
        return HttpResponseRedirect(f"{site_url}{request.get_full_path()}")
    return None


def static_page(name: str):
    @require_GET
    def view(request, **kwargs):
        if not os.path.isdir(settings.FRONTEND_DIR):
            if name == "index.html":
                return JsonResponse({
                    "service": "RuralLearn API",
                    "status": "ok",
                    "version": settings.APP_VERSION,
                    "health": "/api/v1/health/",
                    "docs": "/api/docs/",
                })
            if (redir := _frontend_redirect_if_split(request)) is not None:
                return redir
        return _read(name)

    return view


@require_GET
def role_page(request, role, rest=""):
    """Server-side role routing: a user can only load the shell for their own role."""
    if (redir := _frontend_redirect_if_split(request)) is not None:
        return redir
    user = request.user
    if not user.is_authenticated:
        return HttpResponseRedirect(f"/login/?next={request.path}")
    if ROLE_PREFIX.get(user.role) != role:
        return _read_or_fallback("errors/403.html", 403, "Permission denied")
    return _read("app.html")


@require_GET
def health(request):
    return JsonResponse({"status": "ok", "version": settings.APP_VERSION})


def _wants_json(request) -> bool:
    return request.path.startswith("/api/")


def not_found(request, exception=None):
    if _wants_json(request):
        return JsonResponse({"success": False, "message": "Not found.", "errors": {}}, status=404)
    return _read_or_fallback("errors/404.html", 404, "Not found")


def forbidden(request, exception=None):
    if _wants_json(request):
        return JsonResponse({"success": False, "message": "Permission denied.", "errors": {}}, status=403)
    return _read_or_fallback("errors/403.html", 403, "Permission denied")


def server_error(request):
    if _wants_json(request):
        return JsonResponse({"success": False, "message": "Server error.", "errors": {}}, status=500)
    return _read_or_fallback("errors/500.html", 500, "Server error")


# ---------------------------------------------------------------- private file endpoints (session auth)
from django.http import JsonResponse as _J  # noqa: E402
from django.shortcuts import get_object_or_404  # noqa: E402


def _need_login(request):
    if not request.user.is_authenticated:
        return _J({"success": False, "message": "Authentication required.", "errors": {}}, status=401)


def _forbidden():
    return _J({"success": False, "message": "Permission denied.", "errors": {}}, status=403)


@require_GET
def submission_file(request, pk):
    from apps.assessments.models import Submission
    from apps.core.files import serve_file
    from apps.courses.access import manages_course

    if (r := _need_login(request)) is not None:
        return r
    sub = get_object_or_404(Submission.objects.select_related("assignment__course", "student"), pk=pk)
    if not (sub.student_id == request.user.id or manages_course(request.user, sub.assignment.course)):
        return _forbidden()
    return serve_file(request, sub.file, download_name=f"{sub.student.username}-{os.path.basename(sub.file.name)}", as_attachment=True)


@require_GET
def library_file(request, pk):
    from django.db.models import F

    from apps.core.files import serve_file
    from apps.library.models import LibraryResource

    if (r := _need_login(request)) is not None:
        return r
    item = get_object_or_404(LibraryResource, pk=pk)
    wants_download = request.GET.get("download") == "1"
    if wants_download and not item.allow_download and request.user.role not in ("ADMIN", "TEACHER"):
        return _forbidden()
    if wants_download:
        LibraryResource.objects.filter(pk=pk).update(download_count=F("download_count") + 1)
    return serve_file(request, item.file, download_name=f"{item.title}.{item.file.name.rsplit('.', 1)[-1]}", as_attachment=wants_download)


@require_GET
def message_file(request, pk):
    from apps.community.models import Message
    from apps.core.files import serve_file

    if (r := _need_login(request)) is not None:
        return r
    msg = get_object_or_404(Message, pk=pk)
    if request.user.id not in (msg.sender_id, msg.recipient_id):
        return _forbidden()
    return serve_file(request, msg.attachment, as_attachment=True)
