import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "roomsync.settings")
application = get_wsgi_application()

if os.getenv("HOMIE_NEON_TARGET") and "dpg-" in os.getenv("DATABASE_URL", ""):
    readonly_app = application

    def application(environ, start_response):
        if environ["REQUEST_METHOD"] not in ("GET", "HEAD", "OPTIONS"):
            start_response("503 Service Unavailable", [("Content-Type", "text/plain"), ("Retry-After", "180")])
            return [b"HOMIE is moving databases. Please try again in a few minutes."]
        def readonly_response(status, headers, *args):
            return start_response(status, headers + [("X-Homie-Maintenance", "read-only")], *args)
        return readonly_app(environ, readonly_response)

