from datetime import date, timedelta
from io import BytesIO, StringIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail, signing
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from connections.models import ConnectionRequest, SavedProfile
from listings.models import RoomListing
from matching.engine import compatibility
from moderation.models import UserReport
from profiles.models import HousingPreference, LifestylePreference, Profile
from .models import Location

User = get_user_model()


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class Workflows(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.location = Location.objects.get(city="New Delhi", locality="Saket")
        cls.alex = User.objects.create_user("fictional_alex", "alex@example.test", "Longer!Password78",
                                           email_verified_at=timezone.now())
        cls.sam = User.objects.create_user("fictional_sam", "sam@example.test", "Longer!Password78",
                                          email_verified_at=timezone.now())
        cls.alex_profile = cls.make_profile(cls.alex, "Fictional Alex")
        cls.sam_profile = cls.make_profile(cls.sam, "Fictional Sam")

    @classmethod
    def make_profile(cls, user, name):
        profile = Profile.objects.create(user=user, name=name, age=26, occupation="Designer", current_city="New Delhi",
                                          introduction="Fictional test profile.", discoverable=True, onboarded=True)
        HousingPreference.objects.create(profile=profile, location=cls.location, budget=15000, move_in=date(2027, 2, 1))
        return profile

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        patch = self.settings(MEDIA_ROOT=directory.name)
        patch.enable()
        self.addCleanup(patch.disable)

    @staticmethod
    def photo():
        content = BytesIO()
        Image.new("RGB", (40, 40), "green").save(content, "PNG")
        return SimpleUploadedFile("room.png", content.getvalue(), content_type="image/png")

    def test_registration_verification_login_and_reset(self):
        password = "Another!Good56Password"
        self.assertRedirects(self.client.post(reverse("register"), {
            "username": "new_member", "email": "new@example.test", "password1": password, "password2": password,
        }), reverse("login"))
        user = User.objects.get(username="new_member")
        self.assertIsNone(user.email_verified_at)
        self.assertEqual(len(mail.outbox), 1)
        from urllib.parse import urlsplit
        verification_url = next(line for line in mail.outbox[0].body.splitlines() if line.startswith("http"))
        verify_path = urlsplit(verification_url).path
        self.assertEqual(self.client.get(verify_path).status_code, 200)
        self.client.post(verify_path)
        user.refresh_from_db()
        self.assertIsNotNone(user.email_verified_at)
        self.assertTrue(self.client.login(username=user.username, password=password))
        self.assertRedirects(self.client.post(reverse("logout")), reverse("home"))
        self.assertRedirects(self.client.post(reverse("password_reset"), {"email": user.email}),
                             reverse("password_reset_done"))
        reset_path = next(line for line in mail.outbox[-1].body.splitlines() if line.startswith("http"))
        confirmation = self.client.get(urlsplit(reset_path).path)
        self.assertEqual(confirmation.status_code, 302)
        new_password = "A!DifferentPassword99"
        response = self.client.post(confirmation["Location"], {
            "new_password1": new_password, "new_password2": new_password,
        })
        self.assertRedirects(response, reverse("password_reset_complete"))
        self.assertTrue(self.client.login(username=user.username, password=new_password))

    def test_onboarding_and_privacy(self):
        user = User.objects.create_user("new_person", "person@example.test")
        self.client.force_login(user)
        data = {"name": "Fictional Person", "age": 17, "occupation": "Writer", "current_city": "Noida",
                "introduction": "A fictional test profile."}
        self.assertContains(self.client.post(reverse("onboarding", args=[1]), data), "greater than or equal")
        data.update(age=24, photo=self.photo(), avatar_style="female")
        self.assertRedirects(self.client.post(reverse("onboarding", args=[1]), data), reverse("onboarding", args=[2]))
        self.assertRedirects(self.client.post(reverse("onboarding", args=[2]), {
            "location": self.location.pk, "budget": 12000, "intentions": ["room", "co-rent"],
        }), reverse("onboarding", args=[3]))
        self.assertRedirects(self.client.post(reverse("onboarding", args=[3]), {"sleep": "Night owl"}), reverse("dashboard"))
        profile = Profile.objects.get(user=user)
        self.assertTrue(profile.onboarded)
        self.assertEqual(profile.avatar_style, Profile.Avatar.FEMALE)
        self.assertEqual(profile.housing.intentions, ["room", "co-rent"])
        user.email_verified_at = timezone.now()
        user.save()
        photo_url = reverse("protected-image", args=[profile.photo.name])
        self.assertContains(self.client.get(reverse("onboarding", args=[1])), photo_url)
        public_image = Client().get(photo_url)
        self.assertEqual(public_image.status_code, 200)
        self.assertTrue(b"".join(public_image.streaming_content))
        self.client.post(reverse("privacy"))
        self.assertEqual(Client().get(photo_url).status_code, 404)
        owner_image = self.client.get(photo_url)
        self.assertEqual(owner_image.status_code, 200)
        self.assertTrue(b"".join(owner_image.streaming_content))

    def test_listing_management_and_search(self):
        data = {"title": "Fictional green room", "description": "Test listing", "location": self.location.pk,
                "rent": 12000, "deposit": 10000, "room_type": "private", "furnishing": "furnished",
                "occupancy": "one", "available_from": "2027-02-01"}
        self.assertEqual(self.client.get(reverse("listing-new")).status_code, 302)
        self.client.force_login(self.alex)
        bad = SimpleUploadedFile("not-image.png", b"<html>sample</html>", content_type="image/png")
        self.assertContains(self.client.post(reverse("listing-new"), {**data, "photos": bad}), "could not be read")
        self.client.post(reverse("listing-new"), {**data, "photos": self.photo()})
        room = RoomListing.objects.get()
        url = reverse("room", args=[room.pk])
        self.assertEqual(Client().get(url).status_code, 404)
        self.client.post(reverse("listing-action", args=[room.pk, "publish"]))
        self.assertContains(Client().get(url), room.title)
        self.assertContains(Client().get(reverse("rooms"), {"location": "Saket", "budget": 12000}), room.title)
        self.assertNotContains(Client().get(reverse("rooms"), {"budget": 11999}), room.title)
        self.client.post(reverse("listing-edit", args=[room.pk]), {**data, "title": "Fictional updated room"})
        self.client.force_login(self.sam)
        self.assertEqual(self.client.post(reverse("listing-edit", args=[room.pk]), data).status_code, 404)
        self.client.post(reverse("save-item", args=["room", room.pk]), {"saved": "yes"})
        self.assertContains(self.client.get(url), "Remove saved room")
        self.client.force_login(self.alex)
        self.client.post(reverse("listing-action", args=[room.pk, "unpublish"]))
        self.assertEqual(Client().get(url).status_code, 404)

    def test_discovery_connections_consent_reporting_and_blocking(self):
        self.client.force_login(self.alex)
        profile = self.sam_profile
        person_url = reverse("person", args=[profile.pk])
        self.assertContains(self.client.get(reverse("people"), {"occupation": "design"}), profile.name)
        self.assertNotContains(self.client.get(person_url), self.sam.email)
        self.client.post(reverse("save-item", args=["profile", profile.pk]), {"saved": "yes"})
        self.assertEqual(SavedProfile.objects.count(), 1)
        connect = reverse("connect", args=["profile", profile.pk])
        self.assertEqual(self.client.get(connect).status_code, 405)
        for _ in range(2):
            self.client.post(connect)
        item = ConnectionRequest.objects.get()
        accept = reverse("connection-action", args=[item.pk, "accept"])
        self.assertEqual(self.client.post(accept).status_code, 403)
        self.client.force_login(self.sam)
        self.client.post(reverse("connect", args=["profile", self.alex_profile.pk]))
        self.assertEqual(ConnectionRequest.objects.count(), 1)
        self.client.post(accept)
        self.assertNotContains(self.client.get(reverse("dashboard")), self.alex.email)
        self.client.post(reverse("connection-action", args=[item.pk, "share"]))
        self.client.force_login(self.alex)
        self.assertNotContains(self.client.get(reverse("dashboard")), self.sam.email)
        self.client.post(reverse("connection-action", args=[item.pk, "share"]))
        self.assertContains(self.client.get(reverse("dashboard")), self.sam.email)
        self.client.post(reverse("connection-action", args=[item.pk, "revoke"]))
        self.assertNotContains(self.client.get(reverse("dashboard")), self.sam.email)
        self.client.post(reverse("report", args=["profile", profile.pk]), {"reason": "Fictional report.", "category": "safety"})
        self.assertEqual(UserReport.objects.count(), 1)
        self.client.post(reverse("block", args=[self.sam.pk]))
        self.assertEqual(self.client.get(person_url).status_code, 404)
        self.assertNotContains(self.client.get(reverse("dashboard")), self.sam.email)
        item.refresh_from_db()
        self.assertEqual(item.status, ConnectionRequest.Status.CLOSED)

    def test_report_threshold_counts_distinct_pending_reporters(self):
        url = reverse("report", args=["profile", self.sam_profile.pk])
        data = {"category": "spam", "reason": "Repeated broker solicitations."}
        self.client.force_login(self.alex)
        self.client.post(url, data)
        self.client.post(url, data)
        for index in range(2):
            reporter = User.objects.create_user(f"reporter{index}", f"report{index}@example.test")
            self.client.force_login(reporter)
            self.assertFalse(UserReport.objects.filter(escalated=True).exists())
            self.client.post(url, data)
        self.assertEqual(UserReport.objects.filter(escalated=True).count(), 4)

    def test_database_constraints_and_csrf(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Location.objects.create(city=self.location.city, locality=self.location.locality)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.alex)
        self.assertEqual(client.post(reverse("block", args=[self.sam.pk])).status_code, 403)

    def test_health_and_home(self):
        self.assertEqual(self.client.get(reverse("health")).json(), {"status": "ok"})
        self.assertContains(self.client.get(reverse("home")), "Find your kind")

    def test_bootstrap_creates_a_separate_staff_login_once(self):
        config = {
            "ROOMSYNC_ADMIN_USERNAME": "fictional_admin",
            "ROOMSYNC_ADMIN_EMAIL": "admin@example.test",
            "ROOMSYNC_ADMIN_PASSWORD": "Unique-Metal-Peach-Falcon-45!",
        }
        with patch.dict("os.environ", config):
            call_command("bootstrap_admin", stdout=StringIO())
            call_command("bootstrap_admin", stdout=StringIO())
        self.assertEqual(User.objects.filter(is_superuser=True).count(), 1)
        self.client.force_login(self.alex)
        admin_index = reverse("admin:index")
        self.assertRedirects(self.client.get(admin_index), f"/staff/login/?next={admin_index}")
        self.client.logout()
        response = self.client.post("/staff/login/?next=/staff/", {
            "username": config["ROOMSYNC_ADMIN_USERNAME"], "password": config["ROOMSYNC_ADMIN_PASSWORD"],
        })
        self.assertRedirects(response, admin_index, fetch_redirect_response=False)
        self.assertRedirects(self.client.get(admin_index), "/staff/verify/")

    def test_demo_catalog_can_be_seeded_twice_and_filtered(self):
        for _ in range(2):
            call_command("seed_demo_catalog", stdout=StringIO())
        self.assertEqual(RoomListing.objects.filter(owner__is_demo=True).count(), 15)
        self.assertEqual(Profile.objects.filter(user__is_demo=True).count(), 12)
        query = {"location": "Saket", "budget": 20000, "move_in": timezone.localdate() + timedelta(days=16)}
        room_results = self.client.get(reverse("rooms"), query)
        self.assertContains(room_results, "Quiet private room near Saket Metro")
        self.assertContains(room_results, "Furnished room with a balcony")
        self.assertNotContains(room_results, "Large room in a two-bedroom flat")
        self.assertNotContains(room_results, "Saket paying guest room with Wi-Fi")
        pg_results = self.client.get(reverse("pg"), query)
        self.assertContains(pg_results, "Saket paying guest room with Wi-Fi")
        self.assertNotContains(pg_results, "Furnished room with a balcony")
        mixed = self.client.get(reverse("explore"), {**query, "sort": "price"})
        self.assertContains(mixed, "Saket paying guest room with Wi-Fi")
        self.assertContains(mixed, "Anaya Mehta")
        self.assertContains(mixed, "Quiet private room near Saket Metro")
        self.assertEqual(mixed.context["page"].paginator.count, 5)
        self.assertNotContains(self.client.get(reverse("rooms"), {**query, "catalog": "live"}), "Fictional listing")
        people_results = self.client.get(reverse("people"), {**query, "catalog": "demo", "sleep": "Early riser"})
        self.assertContains(people_results, "Anaya Mehta")
        self.assertNotContains(people_results, "Kunal Arora")
        demo = Profile.objects.get(name="Anaya Mehta")
        self.assertFalse(demo.user.has_usable_password())
        response = self.client.get(reverse("person", args=[demo.pk]))
        self.assertContains(response, "Fictional person")
        self.assertContains(response, 'aria-label="Female avatar"')
        self.assertNotContains(response, "Email verified")
        self.client.force_login(self.alex)
        self.assertEqual(self.client.post(reverse("connect", args=["profile", demo.pk])).status_code, 403)

    def test_https_login_form_reaches_dashboard_with_csrf_enabled(self):
        client = Client(enforce_csrf_checks=True)
        login_url = reverse("login")
        page = client.get(login_url, secure=True)
        self.assertEqual(page["Referrer-Policy"], "same-origin")
        credentials = {
            "username": self.alex.username,
            "password": "Longer!Password78",
            "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        }
        response = client.post(
            login_url, credentials, secure=True, HTTP_REFERER=f"https://testserver{login_url}",
        )
        self.assertRedirects(response, reverse("dashboard"))


class MatchingTests(TestCase):
    def setUp(self):
        self.first = User.objects.create_user("fictional_one", "one@example.test")
        self.second = User.objects.create_user("fictional_two", "two@example.test")
        Workflows.location = Location.objects.get(city="New Delhi", locality="Saket")
        self.a = Workflows.make_profile(self.first, "Fictional A")
        self.b = Workflows.make_profile(self.second, "Fictional B")

    def test_default_weights_and_breakdown(self):
        LifestylePreference.objects.create(profile=self.a, smoking="Smoke-free")
        LifestylePreference.objects.create(profile=self.b, smoking="Outdoors only")
        result = compatibility(self.a, self.b)
        self.assertEqual(result.score, 67)
        self.assertEqual(result.breakdown["Lifestyle"], 0)
        self.assertIn("Matching preferred locality", result.explanations)

    def test_missing_answers_are_excluded_and_weighting_configurable(self):
        self.assertEqual(compatibility(self.a, self.b).score, 100)
        LifestylePreference.objects.create(profile=self.a, sleep="Early riser", guests="Rare guests")
        LifestylePreference.objects.create(profile=self.b, sleep="Night owl")
        result = compatibility(self.a, self.b, weights={"lifestyle": 1})
        self.assertEqual(result.score, 0)
        self.assertEqual(compatibility(self.a, self.b, weights={"room": 1}).score, None)

    def test_partial_lifestyle_overlap_ignores_blank_answers(self):
        LifestylePreference.objects.create(profile=self.a, sleep="Early riser", guests="Rare guests")
        LifestylePreference.objects.create(profile=self.b, sleep="Early riser")
        result = compatibility(self.a, self.b)
        self.assertEqual(result.score, 100)
        self.assertIn("Compatible sleeping schedules", result.explanations)
