"""Session-authenticated file endpoints (browser media tags cannot send bearer tokens)."""
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET

from apps.core.files import serve_file
from apps.users.models import Role

from .access import can_access_content, manages_course
from .models import LessonResource


def _auth(request):
    return None if request.user.is_authenticated else JsonResponse({"success": False, "message": "Authentication required.", "errors": {}}, status=401)


def _deny():
    return JsonResponse({"success": False, "message": "Permission denied.", "errors": {}}, status=403)


@require_GET
def resource_file(request, pk):
    if (resp := _auth(request)) is not None:
        return resp
    res = get_object_or_404(LessonResource.objects.select_related("lesson__module__course"), pk=pk)
    course = res.lesson.module.course
    if not can_access_content(request.user, course):
        return _deny()
    wants_download = request.GET.get("download") == "1"
    if wants_download and not (res.allow_download or manages_course(request.user, course)):
        return _deny()
    return serve_file(request, res.file, download_name=f"{res.title}.{res.file.name.rsplit('.', 1)[-1]}", as_attachment=wants_download)


@require_GET
def resource_captions(request, pk):
    if (resp := _auth(request)) is not None:
        return resp
    res = get_object_or_404(LessonResource.objects.select_related("lesson__module__course"), pk=pk)
    if not can_access_content(request.user, res.lesson.module.course):
        return _deny()
    transcript = getattr(res, "transcript", None)
    if transcript is None or transcript.status != "COMPLETED":
        raise Http404("No captions available.")
    return HttpResponse(transcript.to_vtt(), content_type="text/vtt; charset=utf-8")
