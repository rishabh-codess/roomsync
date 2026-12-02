from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from core.query import blocked_ids, people_for, rooms_for
from core.security import rate_limit
from listings.models import RoomListing
from notifications.models import Notification
from .models import BlockedUser, ConnectionRequest, SavedListing, SavedProfile

User = get_user_model()
Status = ConnectionRequest.Status


def lock_pair(first, second):
    low, high = sorted([first, second])
    list(User.objects.select_for_update().filter(pk__in=[low, high]).order_by("pk"))
    return low, high


@login_required
@require_POST
def save_item(request, kind, pk):
    if kind == "profile":
        profile = get_object_or_404(people_for(request.user).exclude(user=request.user), pk=pk)
        model, target, destination = SavedProfile, {"profile": profile}, "person"
    elif kind == "room":
        listing = get_object_or_404(rooms_for(request.user), pk=pk)
        model, target, destination = SavedListing, {"listing": listing}, "room"
    else:
        return HttpResponseForbidden("Unknown item type.")
    if request.POST.get("saved") == "yes":
        model.objects.get_or_create(owner=request.user, **target)
    else:
        model.objects.filter(owner=request.user, **target).delete()
    return redirect(destination, pk=pk)


@login_required
@require_POST
@rate_limit("connection", 20)
@transaction.atomic
def connect(request, pk, source):
    if not request.user.email_verified_at:
        messages.error(request, "Verify your email before sending connection requests.")
        return redirect("settings")
    if source == "profile":
        target = get_object_or_404(people_for(request.user).exclude(user=request.user), pk=pk).user
        destination = "person"
    elif source == "room":
        target = get_object_or_404(rooms_for(request.user).exclude(owner=request.user), pk=pk).owner
        destination = "room"
    else:
        return HttpResponseForbidden("Unknown connection source.")
    if target.is_demo:
        return HttpResponseForbidden("Demo profiles and listings cannot receive connections.")
    low, high = lock_pair(request.user.pk, target.pk)
    if target.pk in blocked_ids(request.user):
        return HttpResponseForbidden("This connection is unavailable.")
    _, created = ConnectionRequest.objects.get_or_create(low_user_id=low, high_user_id=high,
        defaults={"sender": request.user, "recipient": target})
    if created:
        Notification.objects.create(recipient=target, message="You received a connection request.")
    messages.success(request, "Connection request sent." if created else "A connection already exists. Check your dashboard.")
    return redirect(destination, pk=pk)


@login_required
@require_POST
@transaction.atomic
def change(request, pk, action):
    participant = Q(sender=request.user) | Q(recipient=request.user)
    connection = get_object_or_404(ConnectionRequest.objects.filter(participant), pk=pk)
    lock_pair(connection.low_user_id, connection.high_user_id)
    connection = get_object_or_404(ConnectionRequest.objects.select_for_update().filter(participant), pk=pk)
    sender = connection.sender_id == request.user.pk
    other = connection.recipient if sender else connection.sender
    if not other.is_active or other.pk in blocked_ids(request.user):
        return HttpResponseForbidden("This connection is unavailable.")
    if connection.status == Status.PENDING and action in {"accept", "reject"} and not sender:
        connection.status = Status.ACCEPTED if action == "accept" else Status.REJECTED
        Notification.objects.create(recipient=other, message=f"A connection request was {connection.status}.")
    elif connection.status == Status.PENDING and sender and action == "withdraw":
        connection.status = Status.WITHDRAWN
        Notification.objects.create(recipient=other, message="A connection request was withdrawn.")
    elif connection.status == Status.ACCEPTED and action in {"share", "revoke"}:
        field = "sender_shares" if sender else "recipient_shares"
        setattr(connection, field, action == "share")
    else:
        return HttpResponseForbidden("This action is unavailable.")
    connection.save()
    return redirect("dashboard")


@login_required
@require_POST
@transaction.atomic
def block(request, pk):
    target = get_object_or_404(User, pk=pk, is_active=True)
    if target == request.user:
        return HttpResponseForbidden("You cannot block yourself.")
    low, high = lock_pair(request.user.pk, target.pk)
    BlockedUser.objects.get_or_create(owner=request.user, blocked=target)
    ConnectionRequest.objects.filter(low_user_id=low, high_user_id=high).update(
        status=Status.CLOSED, sender_shares=False, recipient_shares=False)
    SavedProfile.objects.filter(Q(owner=request.user, profile__user=target) |
                                Q(owner=target, profile__user=request.user)).delete()
    SavedListing.objects.filter(Q(owner=request.user, listing__owner=target) |
                                Q(owner=target, listing__owner=request.user)).delete()
    messages.success(request, "User blocked.")
    return redirect("settings")


@login_required
@require_POST
def unblock(request, pk):
    BlockedUser.objects.filter(owner=request.user, blocked_id=pk).delete()
    messages.success(request, "User unblocked.")
    return redirect("settings")
