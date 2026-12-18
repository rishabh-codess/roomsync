import logging
import re
from unittest.mock import Mock

from django.contrib import admin
from django.core import mail
from django.test import Client, TestCase
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.models import User
from .models import PendingMediaDeletion
from .protection import SafeLog
from .signals import delete_media
from django.core.management import call_command
from django.core.files.storage import default_storage
from io import StringIO
from unittest.mock import patch
from listings.models import RoomListing, ListingImage


class SecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_superuser("staff1", "first@example.org", "testonly")
        cls.member = User.objects.create_user("member1", "second@example.org", "testonly")

    def test_staff_enroll_and_replay(self):
        self.client.force_login(self.staff)
        self.assertRedirects(self.client.get("/staff/"), "/staff/verify/")
        self.client.post("/staff/verify/", {"send": "1"})
        code = re.search(r"[0-9]{8}", mail.outbox[0].body)[0]
        other = Client()
        other.force_login(self.staff)
        other.post("/staff/verify/", {"code": code})
        self.assertNotIn("setup_key", other.session)
        self.client.post("/staff/verify/", {"code": code})
        key = bytes.fromhex(self.client.session["setup_key"])
        token = f"{totp(key):06d}"
        self.assertRedirects(self.client.post("/staff/verify/", {"code": token}), "/staff/")
        self.assertNotIn("setup_key", self.client.session)
        self.assertEqual(TOTPDevice.objects.filter(confirmed=True).count(), 1)
        other.post("/staff/verify/", {"code": token})
        self.assertRedirects(other.get("/staff/"), "/staff/verify/")
        self.assertFalse(admin.site.is_registered(TOTPDevice))

    def test_regular_user_cannot_enroll_staff_device(self):
        self.client.force_login(self.member)
        self.assertEqual(self.client.post("/staff/verify/", {"send": "1"}).status_code, 403)
        self.assertFalse(mail.outbox)

    def test_headers(self):
        for path in ["/", "/login/", "/rooms/", "/people/", "/privacy/", "/delete-account/"]:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertIn("script-src 'self'", response["Content-Security-Policy"])
            self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(self.client.get("/verify/invalid/")["Referrer-Policy"], "no-referrer")

    def test_redact_failed_request(self):
        record = logging.makeLogRecord(dict(name="django.request", msg="bad /verify/private/"))
        SafeLog().filter(record)
        self.assertNotIn("private", record.getMessage())

    def test_delete_removes_photos_only_for_owner(self):
        call_command("seed_demo_catalog", stdout=StringIO())
        room = RoomListing.objects.first()
        owner = room.owner
        owner.set_password("temporary-password")
        owner.is_demo = False
        owner.save()
        ListingImage.objects.create(listing=room, image="rooms/delete-test.jpg")
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(f"/rooms/{room.pk}/edit/").status_code, 404)
        self.assertTrue(RoomListing.objects.filter(pk=room.pk).exists())
        self.client.force_login(owner)
        with patch.object(default_storage, "delete") as remove:
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post("/settings/delete/", {"password": "temporary-password"})
            remove.assert_any_call("rooms/delete-test.jpg")
        self.assertFalse(User.objects.filter(pk=owner.pk).exists())
        self.assertTrue(User.objects.filter(pk=self.member.pk).exists())
        self.assertFalse(PendingMediaDeletion.objects.exists())

    def test_retry_cleanup(self):
        job = PendingMediaDeletion.objects.create(name="profiles/test.jpg")
        storage = Mock()
        storage.delete.side_effect = OSError()
        with self.assertLogs("core.signals", level="ERROR"):
            delete_media(job, storage)
        self.assertTrue(PendingMediaDeletion.objects.exists())
        storage.delete.side_effect = None
        delete_media(job, storage)
        self.assertFalse(PendingMediaDeletion.objects.exists())

    def test_revoke_own_sessions_only(self):
        other, separate = Client(), Client()
        self.client.force_login(self.member)
        other.force_login(self.member)
        separate.force_login(self.staff)
        self.assertEqual(self.client.get("/settings/logout-all/").status_code, 405)
        self.client.post("/settings/logout-all/")
        self.assertNotIn("_auth_user_id", other.session)
        self.assertIn("_auth_user_id", separate.session)

    def test_account_throttle_across_clients(self):
        for index in range(6):
            result = self.client.post("/password/reset/", {"email": "unknown@example.org"},
                                      REMOTE_ADDR=f"192.0.2.{index}")
        self.assertEqual(result.status_code, 429)
