from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import User


@override_settings(TWILIO_API_KEY_SID="test", TWILIO_API_KEY_SECRET="test", TWILIO_VERIFY_SERVICE_SID="test")
class MobileVerificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("member", "member@example.test", email_verified_at=timezone.now())
        self.client.force_login(self.user)

    @patch("accounts.mobile.verify_api")
    def test_only_provider_approval_for_pending_challenge_verifies(self, api):
        sid = "VE" + "a" * 32
        api.return_value = {"sid": sid, "status": "pending"}
        self.client.post(reverse("mobile-send"), {"phone": "98765 43210"})
        api.assert_called_once_with("Verifications", To="+919876543210", Channel="sms")
        self.client.post(reverse("mobile-send"), {"phone": "9876543210"})
        self.assertEqual(api.call_count, 1)
        self.client.post(reverse("mobile-check"), {"code": "123456"})
        self.user.refresh_from_db()
        self.assertIsNone(self.user.mobile_verified_at)
        api.return_value = {"sid": sid, "status": "approved"}
        self.client.post(reverse("mobile-check"), {"code": "654321"})
        api.assert_called_with("VerificationCheck", VerificationSid=sid, Code="654321")
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.mobile_verified_at)
        self.assertEqual(self.user.mobile_suffix, "3210")
        self.assertNotIn("mobile_challenge", self.client.session)

    @override_settings(TWILIO_API_KEY_SECRET="")
    @patch("accounts.mobile.verify_api")
    def test_unconfigured_service(self, api):
        self.client.post(reverse("mobile-send"), {"phone": "9876543210"})
        api.assert_not_called()
        self.assertContains(self.client.get(reverse("settings")), "awaiting activation")
