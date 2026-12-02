import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction


class Command(BaseCommand):
    help = "Create the first administrator from temporary deployment environment variables."

    def add_arguments(self, parser):
        parser.add_argument("--optional", action="store_true", help="Warn about invalid setup values without failing the deploy.")

    def handle(self, *args, **options):
        try:
            self.create_admin()
        except CommandError as exc:
            if not options["optional"]:
                raise
            self.stderr.write(self.style.WARNING(f"Administrator setup skipped: {exc}"))

    def create_admin(self):
        username = os.getenv("ROOMSYNC_ADMIN_USERNAME", "").strip()
        email = os.getenv("ROOMSYNC_ADMIN_EMAIL", "").strip().lower()
        password = os.getenv("ROOMSYNC_ADMIN_PASSWORD", "")
        if not any((username, email, password)):
            return
        if not all((username, email, password)):
            raise CommandError("Set all three ROOMSYNC_ADMIN variables to create the first administrator.")

        user_model = get_user_model()
        try:
            with transaction.atomic():
                if user_model.objects.filter(is_superuser=True).exists():
                    self.stdout.write("Administrator setup skipped because a superuser already exists.")
                    return
                admin = user_model(username=username, email=email, is_staff=True, is_superuser=True)
                admin.full_clean(exclude=["password"])
                validate_password(password, admin)
                admin.set_password(password)
                admin.save(force_insert=True)
        except ValidationError as exc:
            raise CommandError(
                "Use a new username, an unused email address, and a strong, unique password."
            ) from exc
        except IntegrityError as exc:
            raise CommandError("The administrator username or email is already in use.") from exc
        self.stdout.write(self.style.SUCCESS("RoomSync administrator created. Remove the bootstrap variables."))
