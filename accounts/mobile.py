import base64
import json
import re
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST

from core.models import RateBucket
from core.security import rate_limit
from .models import User


def configured():
    return all((settings.TWILIO_API_KEY_SID, settings.TWILIO_API_KEY_SECRET, settings.TWILIO_VERIFY_SERVICE_SID))


def verify_api(resource, **fields):
    credentials = f"{settings.TWILIO_API_KEY_SID}:{settings.TWILIO_API_KEY_SECRET}"
    auth = base64.b64encode(credentials.encode()).decode()
    url = f"https://verify.twilio.com/v2/Services/{settings.TWILIO_VERIFY_SERVICE_SID}/{resource}"
    request = Request(url, data=urlencode(fields).encode(), headers={"Authorization": f"Basic {auth}"})
    with urlopen(request, timeout=8) as response:
        return json.load(response)


def notice(request, message):
    messages.info(request, message)
    return redirect("settings")


@transaction.atomic
def reserve_sms(digest):
    now = timezone.now()
    # Limit spend across accounts as well as repeated sends to one destination.
    for key, limit, period in [("verify-sms-total", 100, timedelta(hours=1)),
                               (digest, 1, timedelta(minutes=1))]:
        bucket, _ = RateBucket.objects.select_for_update().get_or_create(key=key, defaults={"window": now})
        if bucket.window + period <= now:
            bucket.count, bucket.window = 0, now
        if bucket.count >= limit:
            transaction.set_rollback(True)
            return False
        bucket.count += 1
        bucket.save()
    return True


@login_required
@require_POST
@sensitive_post_parameters("phone")
@rate_limit("mobile-send", 3)
@rate_limit("mobile-daily", 6, daily=True)
def send_code(request):
    if not configured() or not request.user.email_verified_at:
        return notice(request, "SMS verification requires an enabled service and a confirmed email.")
    number = re.sub(r"[ ()-]", "", request.POST.get("phone", ""))
    match = re.fullmatch(r"(?:\+91)?([6-9][0-9]{9})", number)
    if not match:
        return notice(request, "Enter a 10-digit Indian mobile number, optionally starting with +91.")
    number = "+91" + match[1]
    digest = salted_hmac("homie.mobile", number, algorithm="sha256").hexdigest()
    if not reserve_sms(digest):
        return notice(request, "Please wait before requesting another text.")
    try:
        result = verify_api("Verifications", To=number, Channel="sms")
    except (URLError, OSError, ValueError):
        return notice(request, "The SMS service could not send a code. Please try again later.")
    if result.get("status") != "pending" or not re.fullmatch(r"VE[0-9a-fA-F]{32}", result.get("sid") or ""):
        return notice(request, "The SMS service could not start verification.")
    request.session["mobile_challenge"] = {
        "sid": result["sid"], "owner": request.user.pk, "digest": digest,
        "suffix": number[-4:], "expires": timezone.now().timestamp() + 600,
    }
    return notice(request, "Check your text messages and enter the code below.")


@login_required
@require_POST
@sensitive_post_parameters("code")
@rate_limit("mobile-check", 5)
def check_code(request):
    pending = request.session.get("mobile_challenge", {})
    if not configured() or not request.user.email_verified_at or pending.get("owner") != request.user.pk or pending.get("expires", 0) <= timezone.now().timestamp():
        request.session.pop("mobile_challenge", None)
        return notice(request, "Request a new code to verify your mobile.")
    code = request.POST.get("code", "").strip()
    if not re.fullmatch(r"[0-9]{4,10}", code):
        return notice(request, "Enter the numeric code from your text message.")
    try:
        result = verify_api("VerificationCheck", VerificationSid=pending["sid"], Code=code)
    except HTTPError as exc:
        if exc.code == 404:
            request.session.pop("mobile_challenge", None)
        return notice(request, "The code could not be confirmed. Check the code or request another.")
    except (URLError, OSError, ValueError):
        return notice(request, "The SMS service is unavailable. Please try again later.")
    if result.get("status") != "approved" or result.get("sid") != pending["sid"]:
        return notice(request, "The code could not be confirmed.")
    request.session.pop("mobile_challenge", None)
    try:
        with transaction.atomic():
            User.objects.filter(pk=request.user.pk).update(mobile_digest=pending["digest"],
                mobile_suffix=pending["suffix"], mobile_verified_at=timezone.now())
    except IntegrityError:
        return notice(request, "This number cannot be linked to this account.")
    return notice(request, "Your mobile number is verified.")
