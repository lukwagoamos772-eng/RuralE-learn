from django.middleware.gzip import GZipMiddleware

SKIP_PREFIXES = ("video/", "audio/", "image/", "application/pdf", "application/zip", "application/octet-stream")


class SelectiveGZipMiddleware(GZipMiddleware):
    """Compress text/JSON for low-bandwidth links, but never media or partial content."""

    def process_response(self, request, response):
        ctype = response.get("Content-Type", "")
        if response.streaming or response.status_code == 206 or ctype.startswith(SKIP_PREFIXES):
            return response
        return super().process_response(request, response)


class SecurityHeadersMiddleware:
    CSP = (
        "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
        "style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self' ws: wss:; "
        "frame-ancestors 'self'; base-uri 'self'; form-action 'self'"
    )
    RELAXED_PREFIXES = ("/django-admin/", "/api/docs/", "/api/schema/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("Referrer-Policy", "same-origin")
        response.setdefault("Permissions-Policy", "camera=(self), microphone=(self), geolocation=()")
        if not request.path.startswith(self.RELAXED_PREFIXES):
            response.setdefault("Content-Security-Policy", self.CSP)
        return response
