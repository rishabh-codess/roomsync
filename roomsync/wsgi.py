import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "roomsync.settings")
# Only management commands need the schema owner. A separately provisioned
# runtime credential can be rolled out without changing the migration target.
if os.getenv("HOMIE_RUNTIME_DATABASE_URL"):
    os.environ["HOMIE_NEON_TARGET"] = os.environ.pop("HOMIE_RUNTIME_DATABASE_URL")
application = get_wsgi_application()
