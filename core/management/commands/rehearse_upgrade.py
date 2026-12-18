"""Exercise additive migrations and restore a synthetic database entirely in RAM."""
import sqlite3
from io import StringIO

from django.core.management import BaseCommand, CommandError, call_command
from django.db import connection


class Command(BaseCommand):
    help = "Run with DATABASE_URL=sqlite:///:memory: and no Neon target."

    def handle(self, **options):
        if connection.vendor != "sqlite" or connection.settings_dict["NAME"] != ":memory:":
            raise CommandError("Only an in-memory SQLite database may be used.")
        from accounts.models import User
        from listings.models import RoomListing, ListingImage
        from django.db.migrations.executor import MigrationExecutor
        executor = MigrationExecutor(connection)
        targets = [node for node in executor.loader.graph.leaf_nodes()
                   if node[0] not in {"core", "otp_totp"}]
        executor.migrate(targets + [("core", "0002_delhi_ncr_catalog")])
        call_command("seed_demo_catalog", stdout=StringIO())
        User.objects.create_user("example", "user@example.org", "synthetic-password")
        ListingImage.objects.create(listing=RoomListing.objects.first(), image="rooms/example.jpg")

        def rows(db):
            tables = ("accounts_user", "profiles_profile", "listings_roomlisting", "listings_listingimage")
            return [db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in tables]

        original = sqlite3.connect(":memory:")
        connection.connection.backup(original)
        before = rows(original)
        call_command("migrate", interactive=False, verbosity=0)
        restored = sqlite3.connect(":memory:")
        connection.connection.backup(restored)
        if rows(restored) != before or not all(before):
            raise CommandError("Restored rows differ from the pre-upgrade snapshot.")
        self.stdout.write(f"Restored unchanged users, profiles, rooms, photos: {list(map(len, before))}")
