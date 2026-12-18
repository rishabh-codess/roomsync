from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path
from django.views.generic import TemplateView
from accounts import views as accounts
from accounts import mobile, staff
from connections import views as connections
from core import views as core
from core.media import serve_image
from core.security import rate_limit
from listings import views as listings
from moderation import views as moderation
from profiles import views as profiles


# Authenticator seeds must never be editable through the password-based admin.
from django_otp.plugins.otp_totp.models import TOTPDevice

if admin.site.is_registered(TOTPDevice):
    admin.site.unregister(TOTPDevice)


def auth_form(view, title, **kwargs):
    return view.as_view(template_name="auth.html", extra_context={"title": title}, **kwargs)


urlpatterns = [
    path("manifest.webmanifest", TemplateView.as_view(
        template_name="manifest.webmanifest", content_type="application/manifest+json"), name="app-manifest"),
    path("sw.js", TemplateView.as_view(
        template_name="sw.js", content_type="text/javascript"), name="app-worker"),
    path("settings/mobile/send/", mobile.send_code, name="mobile-send"),
    path("settings/mobile/check/", mobile.check_code, name="mobile-check"),
    path("images/<path:name>/", serve_image, name="protected-image"),
    path("", core.home, name="home"),
    path("safety/", TemplateView.as_view(template_name="safety.html"), name="safety"),
    path("healthz/", core.health, name="health"),
    path("staff/verify/", staff.verify, name="staff-verify"),
    path("staff/login/", rate_limit("admin-login", 30)(rate_limit("staff-account", 10, field="username")(admin.site.login))),
    path("staff/", admin.site.urls),
    path("register/", accounts.register, name="register"),
    path("login/", rate_limit("login", 30)(rate_limit("login-account", 10, field="username")(auth_form(auth.LoginView, "Welcome back"))), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("verify/resend/", accounts.resend, name="resend"),
    path("verify/<str:token>/", accounts.verify, name="verify"),
    path("password/reset/", rate_limit("password-reset", 15)(rate_limit("reset-email", 5, field="email")(auth_form(
        auth.PasswordResetView, "Reset your password", email_template_name="registration/password_reset_email.html"))),
        name="password_reset"),
    path("password/sent/", auth_form(auth.PasswordResetDoneView, "Check your email"), name="password_reset_done"),
    path("password/confirm/<uidb64>/<token>/", auth_form(auth.PasswordResetConfirmView, "Choose a new password"),
        name="password_reset_confirm"),
    path("password/complete/", auth_form(auth.PasswordResetCompleteView, "Password updated"), name="password_reset_complete"),
    path("privacy/", TemplateView.as_view(template_name="privacy.html"), name="policy"),
    path("delete-account/", TemplateView.as_view(template_name="privacy.html"), name="deletion-info"),
    path("settings/logout-all/", accounts.logout_all, name="logout-all"),
    path("settings/", accounts.settings_page, name="settings"),
    path("settings/privacy/", accounts.privacy, name="privacy"),
    path("settings/delete/", accounts.delete_account, name="delete-account"),
    path("settings/review/", moderation.request_review, name="request-review"),
    path("onboarding/<int:step>/", profiles.onboarding, name="onboarding"),
    path("dashboard/", core.dashboard, name="dashboard"),
    path("notifications/read/", core.read_notifications, name="notifications-read"),
    path("explore/", core.discover, {"mode": "all"}, name="explore"),
    path("people/", core.discover, {"mode": "people"}, name="people"),
    path("people/<int:pk>/", core.person, name="person"),
    path("rooms/", core.discover, name="rooms"),
    path("pg/", core.discover, {"mode": "pg"}, name="pg"),
    path("rooms/<int:pk>/", listings.detail, name="room"),
    path("rooms/new/", listings.edit, name="listing-new"),
    path("rooms/<int:pk>/edit/", listings.edit, name="listing-edit"),
    path("rooms/<int:pk>/actions/<str:action>/", listings.action, name="listing-action"),
    path("save/<str:kind>/<int:pk>/", connections.save_item, name="save-item"),
    path("connect/<str:source>/<int:pk>/", connections.connect, name="connect"),
    path("connection/<int:pk>/<str:action>/", connections.change, name="connection-action"),
    path("block/<int:pk>/", connections.block, name="block"),
    path("unblock/<int:pk>/", connections.unblock, name="unblock"),
    path("report/<str:kind>/<int:pk>/", moderation.report, name="report"),
]

