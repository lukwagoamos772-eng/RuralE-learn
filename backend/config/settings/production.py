"""Production settings. Requires real environment variables."""
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403
from .base import ALLOWED_HOSTS as _HOSTS
from .base import (
    BASE_DIR,
    CORS_ALLOWED_ORIGIN_REGEXES as _CORS_REGEXES,
    CSRF_TRUSTED_ORIGINS as _CSRF,
    DATA_DIR,
    IS_VERCEL,
    SECRET_KEY as _SECRET,
    env,
    env_bool,
)

DEBUG = False
SECRET_KEY = _SECRET
if SECRET_KEY.startswith("insecure") or len(SECRET_KEY) < 32:
    raise ImproperlyConfigured("Set a strong SECRET_KEY (32+ chars) in the environment.")
if IS_VERCEL:
    ALLOWED_HOSTS = list(_HOSTS)
    if ".vercel.app" not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(".vercel.app")
    for _host_var in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        _h = env(_host_var)
        if _h and _h not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(_h)
    CSRF_TRUSTED_ORIGINS = list(_CSRF)
    if "https://*.vercel.app" not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append("https://*.vercel.app")
    for _host_var in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        _h = env(_host_var)
        if _h and f"https://{_h}" not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(f"https://{_h}")
    CORS_ALLOWED_ORIGIN_REGEXES = list(_CORS_REGEXES)
    if r"^https://.*\.vercel\.app$" not in CORS_ALLOWED_ORIGIN_REGEXES:
        CORS_ALLOWED_ORIGIN_REGEXES.append(r"^https://.*\.vercel\.app$")
    WHITENOISE_USE_FINDERS = True
    STORAGES["staticfiles"] = {"BACKEND": "whitenoise.storage.StaticFilesStorage"}  # noqa: F405
elif not env("ALLOWED_HOSTS"):
    raise ImproperlyConfigured("Set ALLOWED_HOSTS in the environment.")

HTTPS_ENABLED = env_bool("HTTPS_ENABLED", True)
SECURE_SSL_REDIRECT = HTTPS_ENABLED
SESSION_COOKIE_SECURE = HTTPS_ENABLED
CSRF_COOKIE_SECURE = HTTPS_ENABLED
SESSION_COOKIE_HTTPONLY = True
SECURE_HSTS_SECONDS = 31536000 if HTTPS_ENABLED else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = HTTPS_ENABLED
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "SAMEORIGIN"

if env("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = env("EMAIL_HOST")
    EMAIL_PORT = int(env("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = env("EMAIL_HOST_USER")
    EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD")
    EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)

if env("REDIS_URL"):
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": env("REDIS_URL")}}
    CHANNEL_LAYERS = {
        "default": {"BACKEND": "channels_redis.core.RedisChannelLayer", "CONFIG": {"hosts": [env("REDIS_URL")]}}
    }

if env_bool("USE_MINIO", False):  # optional S3-compatible object storage (MinIO / Supabase Storage)
    STORAGES["default"] = {  # noqa: F405
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": env("MINIO_BUCKET", "rurallearn"),
            "endpoint_url": env("MINIO_ENDPOINT"),
            "region_name": env("MINIO_REGION", "us-east-1"),
            "access_key": env("MINIO_ACCESS_KEY"),
            "secret_key": env("MINIO_SECRET_KEY"),
            "addressing_style": "path",
            "default_acl": "private",
            "querystring_auth": False,
        },
    }

if not IS_VERCEL:
    LOG_DIR = DATA_DIR / "logs"
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    LOGGING["handlers"]["file"] = {  # noqa: F405
        "class": "logging.handlers.RotatingFileHandler",
        "filename": str(LOG_DIR / "rurallearn.log"),
        "maxBytes": 5 * 1024 * 1024,
        "backupCount": 5,
        "formatter": "std",
    }
    LOGGING["root"]["handlers"] = ["console", "file"]  # noqa: F405
