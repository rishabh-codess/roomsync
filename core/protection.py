import logging
import os
from urllib.parse import urlsplit


class SafeLog(logging.Filter):
    def filter(self, record):
        if record.name.startswith(("django.request", "django.security")) or getattr(record, "request", None):
            request = getattr(record, "request", None)
            route = getattr(getattr(request, "resolver_match", None), "url_name", None)
            error = record.exc_info[0].__name__ if record.exc_info and record.exc_info[0] else "-"
            record.msg = "request_failed status=%s view=%s error=%s"
            record.args = (getattr(record, "status_code", "-"), route, error)
            record.exc_info = record.exc_text = None
        return True


def headers(get_response):
    host = urlsplit(os.getenv("AWS_S3_ENDPOINT_URL") or "").hostname
    images = "'self' data: blob:"
    if host:
        images += f" https://{host}"
        bucket = os.getenv("AWS_STORAGE_BUCKET_NAME")
        if bucket:
            images += f" https://{bucket}.{host}"

    def protected(request):
        response = get_response(request)
        response["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
            "form-action 'self'; script-src 'self'; style-src 'self'; img-src " + images
        )
        if not request.path.startswith("/static/"):
            response["Cache-Control"] = "private, no-store"
        if request.path.startswith(("/verify/", "/password/confirm/", "/images/")):
            response["Referrer-Policy"] = "no-referrer"
        return response
    return protected
