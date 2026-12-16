from django.contrib import admin
from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.core import views as core

handler404 = "apps.core.views.not_found"
handler403 = "apps.core.views.forbidden"
handler500 = "apps.core.views.server_error"

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/v1/health/", core.health),
    path("api/v1/", include("config.api_urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
    path("files/", include("apps.core.file_urls")),
    path("css/<path:path>", core.asset_file("css")),
    path("js/<path:path>", core.asset_file("js")),
    path("assets/<path:path>", core.asset_file("assets")),
    path("ui/<path:path>", core.ui_file),
    path("service-worker.js", core.service_worker),
    path("manifest.json", core.manifest),
    path("", core.static_page("index.html")),
    path("about/", core.static_page("about.html")),
    path("contact/", core.static_page("contact.html")),
    path("faq/", core.static_page("faq.html")),
    path("terms/", core.static_page("terms.html")),
    path("privacy/", core.static_page("privacy.html")),
    path("offline/", core.static_page("offline.html")),
    path("login/", core.static_page("auth/login.html")),
    path("register/", core.static_page("auth/register.html")),
    path("forgot-password/", core.static_page("auth/forgot_password.html")),
    path("reset-password/", core.static_page("auth/reset_password.html")),
    path("verify-email/", core.static_page("auth/verify_email.html")),
    path("verify-certificate/<str:certificate_id>/", core.static_page("verify.html")),
    re_path(r"^(?P<role>admin|teacher|student|parent)/(?P<rest>.*)$", core.role_page),
    re_path(r"^(?:courses|library|communication|reports)/(?P<rest>.*)$", core.static_page("app.html")),
]
