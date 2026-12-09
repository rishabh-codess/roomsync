import io

from django.core.mail import EmailMessage
from django.test import SimpleTestCase, override_settings
from unittest.mock import patch

from .email_backend import BrevoBackend


@override_settings(BREVO_API_KEY="test", EMAIL_TIMEOUT=5)
class AccountEmailTests(SimpleTestCase):
    def setUp(self):
        self.message = EmailMessage("Verify your HOMIE email", "Verification link",
                                    "HOMIE <sender@example.test>", ["member@example.test"])

    @patch("accounts.email_backend.urlopen")
    def test_acknowledged_verification_email_counts_as_sent(self, send):
        response = io.BytesIO(b'{"messageId":"demo"}')
        response.status = 201
        send.return_value = response
        self.assertEqual(BrevoBackend().send_messages([self.message]), 1)

    @patch("accounts.email_backend.urlopen", side_effect=OSError)
    def test_delivery_failure_is_reported_to_caller(self, send):
        with self.assertRaisesMessage(OSError, "Email delivery failed"):
            BrevoBackend().send_messages([self.message])
        self.assertEqual(BrevoBackend(fail_silently=True).send_messages([self.message]), 0)
