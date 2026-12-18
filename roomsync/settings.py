import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
DEBUG = os.getenv("DEBUG", "true").lower() == "true"
SECRET_KEY = os.getenv("SECRET_KEY") or ("django-insecure-homie-local-development-only" if DEBUG else "")
# The existing Render Blueprint supplies its own DATABASE_URL for legacy deployments.
DATABASE_URL = os.getenv("HOMIE_NEON_TARGET") or os.getenv("DATABASE_URL")
if not DEBUG and (not SECRET_KEY or not DATABASE_URL):
    raise ImproperlyConfigured("Production requires SECRET_KEY and DATABASE_URL.")

ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
if os.getenv("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
if not DEBUG and "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured("Use explicit production hosts.")
OTP_ADMIN_HIDE_SENSITIVE_DATA = True
CSRF_TRUSTED_ORIGINS = os.getenv("CSRF_TRUSTED_ORIGINS", "").split()
INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "django_otp", "django_otp.plugins.otp_totp", "core", "accounts", "profiles", "listings", "connections", "notifications", "moderation",
]
MIDDLEWARE = [
    "core.protection.headers",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "accounts.staff.gate",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "roomsync.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "roomsync.wsgi.application"
DATABASES = {"default": dj_database_url.parse(DATABASE_URL, conn_max_age=60, conn_health_checks=True)
             if DATABASE_URL else {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [{"NAME": "django.contrib.auth.password_validation." + name} for name in (
    "UserAttributeSimilarityValidator", "MinimumLengthValidator", "CommonPasswordValidator", "NumericPasswordValidator",
)]
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "home"
LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
TWILIO_API_KEY_SID = os.getenv("TWILIO_API_KEY_SID", "").strip()
TWILIO_API_KEY_SECRET = os.getenv("TWILIO_API_KEY_SECRET", "").strip()
TWILIO_VERIFY_SERVICE_SID = os.getenv("TWILIO_VERIFY_SERVICE_SID", "").strip()
DISPOSABLE_EMAIL_DOMAINS = {
    domain.strip().lower() for domain in os.getenv(
        "DISPOSABLE_EMAIL_DOMAINS", "mailinator.com,yopmail.com,10minutemail.com,guerrillamail.com"
    ).split(",") if domain.strip()
}
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ["MEDIA_ROOT"]) if os.getenv("MEDIA_ROOT") else BASE_DIR / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage" if DEBUG
                    else "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
USE_CLOUD_MEDIA = bool(os.getenv("AWS_STORAGE_BUCKET_NAME"))
if USE_CLOUD_MEDIA:
    STORAGES["default"] = {"BACKEND": "storages.backends.s3.S3Storage",
                           "OPTIONS": {"default_acl": None, "querystring_auth": True, "file_overwrite": False,
                                       "bucket_name": os.environ["AWS_STORAGE_BUCKET_NAME"],
                                       "region_name": os.getenv("AWS_S3_REGION_NAME") or None,
                                       "endpoint_url": os.getenv("AWS_S3_ENDPOINT_URL")}}
EMAIL_BACKEND = ("django.core.mail.backends.console.EmailBackend" if DEBUG and not os.getenv("EMAIL_HOST")
                 else "django.core.mail.backends.smtp.EmailBackend")
BREVO_API_KEY = os.getenv("BREVO_API_KEY", "").strip()
if BREVO_API_KEY:
    EMAIL_BACKEND = "accounts.email_backend.BrevoBackend"
EMAIL_HOST = os.getenv("EMAIL_HOST", "localhost")
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "true").lower() == "true"
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "HOMIE <accounts@example.test>")
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT = not DEBUG
SESSION_COOKIE_AGE = 60 * 60 * 24 * 7
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG and os.getenv("HSTS_INCLUDE_SUBDOMAINS") == "true"
SECURE_HSTS_PRELOAD = SECURE_HSTS_INCLUDE_SUBDOMAINS and os.getenv("HSTS_PRELOAD") == "true"
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
# HTTPS form submissions without an Origin header need a same-origin referrer.
SECURE_REFERRER_POLICY = "same-origin"
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FILES = 8
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"structured": {"format": "time=%(asctime)s level=%(levelname)s logger=%(name)s %(message)s"}},
    "filters": {"safe": {"()": "core.protection.SafeLog"}},
    "loggers": {"django": {"handlers": ["console"], "propagate": False, "level": "INFO"}},
    "handlers": {"console": {"filters": ["safe"], "class": "logging.StreamHandler", "formatter": "structured"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}




