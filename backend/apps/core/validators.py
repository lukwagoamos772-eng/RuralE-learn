"""Upload security: extension allow-list, size, magic-number sniffing, safe storage names."""
import os
import re
import uuid

from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.deconstruct import deconstructible

KIND_EXTENSIONS = {
    "VIDEO": {"mp4", "webm"},
    "PDF": {"pdf"},
    "SLIDES": {"pptx"},
    "DOCUMENT": {"pdf", "docx", "pptx", "txt"},
    "IMAGE": {"png", "jpg", "jpeg", "gif", "webp"},
    "OTHER": {"pdf", "docx", "pptx", "txt", "png", "jpg", "jpeg", "gif", "webp", "mp4", "webm"},
    "EBOOK": {"pdf", "docx", "txt"},
}
BLOCKED_EXTENSIONS = {"exe", "bat", "cmd", "sh", "php", "py", "js", "html", "htm", "svg", "dll", "msi", "jar", "com", "scr", "ps1"}
SIZE_CLASS = {"VIDEO": "VIDEO", "IMAGE": "IMAGE"}


def _is_text(head: bytes) -> bool:
    if b"\x00" in head:
        return False
    try:
        head.decode("utf-8")
    except UnicodeDecodeError:
        try:
            head[:-3].decode("utf-8")
        except UnicodeDecodeError:
            return False
    return True


MAGIC = {
    "pdf": lambda h: h.startswith(b"%PDF"),
    "png": lambda h: h.startswith(b"\x89PNG"),
    "jpg": lambda h: h.startswith(b"\xff\xd8"),
    "jpeg": lambda h: h.startswith(b"\xff\xd8"),
    "gif": lambda h: h.startswith(b"GIF8"),
    "webp": lambda h: h[:4] == b"RIFF" and h[8:12] == b"WEBP",
    "mp4": lambda h: h[4:8] == b"ftyp",
    "webm": lambda h: h.startswith(b"\x1aE\xdf\xa3"),
    "docx": lambda h: h.startswith(b"PK\x03\x04"),
    "pptx": lambda h: h.startswith(b"PK\x03\x04"),
    "txt": _is_text,
    "vtt": lambda h: h.lstrip(b"\xef\xbb\xbf").startswith(b"WEBVTT"),
}


def file_extension(name: str) -> str:
    return os.path.splitext(name or "")[1].lower().lstrip(".")


def max_upload_bytes(kind: str) -> int:
    from django.conf import settings

    from apps.system.services import get_setting

    cls = SIZE_CLASS.get(kind, "DOCUMENT")
    key = {"VIDEO": "max_upload_mb_video", "DOCUMENT": "max_upload_mb_document", "IMAGE": "max_upload_mb_document"}[cls]
    try:
        mb = min(float(get_setting(key)), float(settings.MAX_UPLOAD_MB[cls]) * 10)
    except Exception:  # noqa: BLE001 - settings table may not exist yet
        mb = settings.MAX_UPLOAD_MB[cls]
    return int(mb * 1024 * 1024)


def validate_upload(upload, allowed_extensions: set[str], max_bytes: int) -> str:
    """Validate an uploaded file and return its lower-case extension."""
    ext = file_extension(upload.name)
    if ext in BLOCKED_EXTENSIONS or ext not in allowed_extensions:
        raise ValidationError(f"File type '.{ext or '?'}' is not allowed. Allowed: {', '.join(sorted(allowed_extensions))}.")
    if upload.size > max_bytes:
        raise ValidationError(f"File is too large. Maximum size is {max_bytes // (1024 * 1024)} MB.")
    if upload.size == 0:
        raise ValidationError("The uploaded file is empty.")
    pos = upload.tell() if hasattr(upload, "tell") else 0
    head = upload.read(2048)
    upload.seek(pos)
    check = MAGIC.get(ext)
    if check is None or not check(head):
        raise ValidationError("The file content does not match its extension.")
    return ext


@deconstructible
class UploadTo:
    """Generate a safe storage path; the user's filename is never used for storage."""

    def __init__(self, prefix: str):
        self.prefix = prefix

    def __call__(self, instance, filename: str) -> str:
        ext = re.sub(r"[^a-z0-9]", "", file_extension(filename))[:6]
        now = timezone.now()
        name = uuid.uuid4().hex + (f".{ext}" if ext else "")
        return f"{self.prefix}/{now:%Y/%m}/{name}"
