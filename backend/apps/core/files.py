"""Serve private media with HTTP Range support (video seeking) and safe headers."""
import mimetypes
import os
import re

from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
from django.utils.http import content_disposition_header

RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)$")
INLINE_SAFE = {"video/mp4", "video/webm", "application/pdf", "image/png", "image/jpeg", "image/gif", "image/webp", "text/plain", "text/vtt"}


def _iter_range(path: str, start: int, length: int, chunk: int = 256 * 1024):
    with open(path, "rb") as fh:
        fh.seek(start)
        remaining = length
        while remaining > 0:
            data = fh.read(min(chunk, remaining))
            if not data:
                break
            remaining -= len(data)
            yield data


def serve_file(request, field_file, download_name: str | None = None, as_attachment: bool = False):
    if not field_file:
        raise Http404("File not found.")
    name = download_name or os.path.basename(field_file.name)
    ctype = mimetypes.guess_type(field_file.name)[0] or "application/octet-stream"
    if ctype not in INLINE_SAFE:
        as_attachment = True
        ctype = "application/octet-stream"
    try:
        path = field_file.path
    except NotImplementedError:
        resp = FileResponse(field_file.open("rb"), content_type=ctype)
        resp["Content-Disposition"] = content_disposition_header(as_attachment, name)
        resp["X-Content-Type-Options"] = "nosniff"
        return resp
    if not os.path.isfile(path):
        raise Http404("File not found.")
    size = os.path.getsize(path)
    header = request.META.get("HTTP_RANGE", "").strip()
    if header:
        match = RANGE_RE.match(header)
        if not match or (not match.group(1) and not match.group(2)):
            return HttpResponse(status=416, headers={"Content-Range": f"bytes */{size}"})
        if match.group(1) == "":
            suffix = int(match.group(2))
            start, end = max(size - suffix, 0), size - 1
        else:
            start = int(match.group(1))
            end = int(match.group(2)) if match.group(2) else size - 1
        end = min(end, size - 1)
        if start > end or start >= size:
            return HttpResponse(status=416, headers={"Content-Range": f"bytes */{size}"})
        length = end - start + 1
        resp = StreamingHttpResponse(_iter_range(path, start, length), status=206, content_type=ctype)
        resp["Content-Range"] = f"bytes {start}-{end}/{size}"
        resp["Content-Length"] = str(length)
    else:
        resp = StreamingHttpResponse(_iter_range(path, 0, size), content_type=ctype)
        resp["Content-Length"] = str(size)
    resp["Accept-Ranges"] = "bytes"
    resp["Content-Disposition"] = content_disposition_header(as_attachment, name)
    resp["X-Content-Type-Options"] = "nosniff"
    resp["Cache-Control"] = "private, max-age=3600"
    return resp
