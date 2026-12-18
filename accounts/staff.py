import base64
import secrets
import time

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.debug import sensitive_post_parameters
from django_otp import login
from django_otp.plugins.otp_totp.models import TOTPDevice

from core.security import rate_limit
from .models import User


def gate(get_response):
    def check(request):
        if (request.path_info not in {"/staff/verify/", "/logout/", "/healthz/"}
                and request.user.is_staff and not request.user.is_verified()):
            return redirect("staff-verify")
        return get_response(request)
    return check


def digest(user, code):
    return salted_hmac("staff-enrollment", f"{user.pk}:{user.email}:{code}").hexdigest()


@login_required
@sensitive_post_parameters()
@rate_limit("staff-factor", 12)
@transaction.atomic
def verify(request):
    if not request.user.is_staff:
        return HttpResponseForbidden()
    if request.user.is_verified():
        return redirect("admin:index")
    user = User.objects.select_for_update().get(pk=request.user.pk)
    device = TOTPDevice.objects.select_for_update().filter(user=user, confirmed=True).first()
    session = request.session
    now = int(time.time())
    if session.get("setup_until", 0) <= now or device:
        session.pop("setup_key", None)
        session.pop("setup_digest", None)
    code = request.POST.get("code", "").strip()
    if request.method == "POST":
        if device or session.get("setup_key"):
            device = device or TOTPDevice(user=user, name="HOMIE", key=session["setup_key"], confirmed=False)
            if len(code) == 6 and code.isascii() and code.isdigit() and device.verify_token(code):
                device.confirmed = True
                device.save()
                session.pop("setup_key", None)
                session.cycle_key()
                login(request, device)
                session.set_expiry(3600)
                return redirect("admin:index")
            if not device.confirmed and device.pk:
                device.delete()
        elif request.POST.get("send"):
            return send_setup(request, user)
        elif session.get("setup_digest") and constant_time_compare(session["setup_digest"], digest(user, code)):
            session.pop("setup_digest")
            session.cycle_key()
            session["setup_key"] = secrets.token_hex(20)
            return redirect("staff-verify")
        messages.error(request, "Invalid or expired code. Wait for a fresh code and try again.")
    key = session.get("setup_key")
    return render(request, "staff_verify.html", {
        "key": base64.b32encode(bytes.fromhex(key)).decode() if key else "",
        "enrolled": bool(device and device.confirmed),
        "sent": bool(session.get("setup_digest")),
    })


@rate_limit("staff-send", 3)
def send_setup(request, user):
    code = f"{secrets.randbelow(10**8):08d}"
    try:
        sent = send_mail("HOMIE staff setup", f"Setup code {code} expires in 10 minutes. Never share it.",
                         None, [user.email])
    except OSError:
        sent = False
    if sent:
        request.session["setup_digest"] = digest(user, code)
        request.session["setup_until"] = int(time.time()) + 600
    else:
        messages.error(request, "Could not send the setup email. Check the staff mailbox configuration.")
    return redirect("staff-verify")
