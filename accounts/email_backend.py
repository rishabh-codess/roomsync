import json
from email.utils import parseaddr
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


def address(value):
    name, email = parseaddr(value)
    return {"email": email, "name": name} if name else {"email": email}


class BrevoBackend(BaseEmailBackend):
    """Deliver HOMIE's account emails through Brevo's HTTPS API."""

    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages:
            if not message.recipients():
                continue
            payload = {
                "sender": address(message.from_email),
                "subject": message.subject,
                "textContent": message.body,
            }
            for key in ("to", "cc", "bcc"):
                recipients = getattr(message, key)
                if recipients:
                    payload[key] = [address(item) for item in recipients]
            request = Request("https://api.brevo.com/v3/smtp/email", data=json.dumps(payload).encode(),
                              headers={"api-key": settings.BREVO_API_KEY, "Content-Type": "application/json"})
            try:
                with urlopen(request, timeout=settings.EMAIL_TIMEOUT) as response:
                    if response.status != 201 or not json.load(response).get("messageId"):
                        raise OSError("Email provider did not acknowledge the message")
            except (OSError, ValueError):
                if not self.fail_silently:
                    raise OSError("Email delivery failed") from None
            else:
                sent += 1
        return sent
