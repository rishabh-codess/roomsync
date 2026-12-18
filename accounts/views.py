import logging
from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.sessions.models import Session
from django.core import signing
from django.db import IntegrityError, transaction
from django.core.mail import send_mail
from django.conf import settings
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from core.security import rate_limit
from .mobile import configured

User = get_user_model()
logger = logging.getLogger(__name__)


class RegistrationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username", "email"]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        domain = email.rsplit("@", 1)[-1]
        if any(domain == blocked or domain.endswith("." + blocked)
               for blocked in settings.DISPOSABLE_EMAIL_DOMAINS):
            raise forms.ValidationError("Use an email address you can keep for account recovery.")
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account already uses this email.")
        return email


def send_verification(request, user):
    token = signing.dumps([user.pk, user.email], salt="email-verification")
    link = request.build_absolute_uri(reverse("verify", args=[token]))
    try:
        send_mail("Verify your HOMIE email", f"Confirm your email address to connect with roommates on HOMIE.\n\n"
                  f"{link}\n\nThis link expires in 24 hours. If you didn't request it, you can ignore this email.",
                  settings.DEFAULT_FROM_EMAIL, [user.email])
    except OSError:
        logger.exception("verification_email_send_failed")
        messages.error(request, "Email delivery failed. You can resend the link from account settings.")
    else:
        messages.success(request, "Check your email for your verification link.")


@rate_limit("registration", 5)
def register(request):
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
        except IntegrityError:
            form.add_error(None, "This username or email is already in use.")
        else:
            send_verification(request, user)
            return redirect("login")
    return render(request, "form.html", {"form": form, "title": "Create your account", "submit": "Create account"})


def verify(request, token):
    try:
        pk, email = signing.loads(token, salt="email-verification", max_age=86400)
    except signing.BadSignature:
        messages.error(request, "This verification link is invalid or expired.")
        return redirect("login")
    if request.method == "POST":
        changed = User.objects.filter(pk=pk, email=email, is_active=True, email_verified_at__isnull=True).update(
            email_verified_at=timezone.now()
        )
        messages.success(request, "Email confirmed." if changed else "This link has already been used or expired.")
        return redirect("dashboard" if request.user.is_authenticated else "login")
    return render(request, "form.html", {"title": "Confirm your email", "submit": "Confirm email"})


@login_required
@require_POST
@rate_limit("verify-resend", 3)
def resend(request):
    if not request.user.email_verified_at:
        send_verification(request, request.user)
    return redirect("settings")


@login_required
@require_POST
@rate_limit("logout-all", 3)
def logout_all(request):
    for session in Session.objects.filter(expire_date__gt=timezone.now()).iterator():
        if session.get_decoded().get("_auth_user_id") == str(request.user.pk):
            session.delete()
    logout(request)
    return redirect("login")


@login_required
def settings_page(request):
    profile = getattr(request.user, "profile", None)
    return render(request, "settings.html", {"profile": profile, "sms_enabled": configured()})


@login_required
@require_POST
def privacy(request):
    profile = getattr(request.user, "profile", None)
    if profile and profile.onboarded:
        profile.discoverable = request.POST.get("visible") == "yes"
        profile.save(update_fields=["discoverable", "updated_at"])
        messages.success(request, "Discovery visibility updated.")
    return redirect("settings")


@login_required
@require_POST
@rate_limit("delete-account", 4)
def delete_account(request):
    user = request.user
    if not user.check_password(request.POST.get("password", "")):
        messages.error(request, "Enter your current password to delete your account.")
        return redirect("settings")
    user.delete()
    logout(request)
    messages.success(request, "Your account has been deleted.")
    return redirect("home")

