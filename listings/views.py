from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from core.query import rooms_for
from connections.models import SavedListing
from core.security import rate_limit
from .forms import ListingForm
from .models import ListingImage, RoomListing


def detail(request, pk):
    rooms = rooms_for(request.user)
    if request.user.is_authenticated:
        own = RoomListing.objects.filter(owner=request.user).exclude(status=RoomListing.Status.REMOVED)
        rooms = rooms | own
    room = get_object_or_404(rooms, pk=pk)
    saved = request.user.is_authenticated and SavedListing.objects.filter(owner=request.user, listing=room).exists()
    return render(request, "room.html", {"room": room, "saved": saved})


@login_required
@rate_limit("listing-write", 25)
def edit(request, pk=None):
    room = get_object_or_404(RoomListing, pk=pk, owner=request.user) if pk else None
    if room and room.status == RoomListing.Status.REMOVED:
        return HttpResponseForbidden("This listing was removed by a moderator.")
    form = ListingForm(request.POST if request.method == "POST" else None, request.FILES if request.method == "POST" else None, instance=room)
    if form.is_valid():
        photos = form.cleaned_data["photos"]
        with transaction.atomic():
            if pk:
                locked = get_object_or_404(RoomListing.objects.select_for_update(), pk=pk, owner=request.user)
                if locked.status == RoomListing.Status.REMOVED:
                    return HttpResponseForbidden("This listing was removed by a moderator.")
                form.instance.status = locked.status
            if pk and form.instance.images.count() + len(photos) > 8:
                form.add_error("photos", "A listing can have at most eight photographs.")
            else:
                listing = form.save(commit=False)
                listing.owner = request.user
                listing.save()
                form.save_m2m()
                for photo in photos:
                    ListingImage.objects.create(listing=listing, image=photo)
                messages.success(request, "Listing saved.")
                return redirect("room", pk=listing.pk)
    return render(request, "housing_editor.html", {"title": "Edit listing" if room else "Create a listing", "form": form,
                                           "submit": "Save listing", "room": room})


@login_required
@require_POST
@transaction.atomic
def action(request, pk, action):
    room = get_object_or_404(RoomListing.objects.select_for_update(), pk=pk, owner=request.user)
    if action == "delete":
        room.delete()
        messages.success(request, "Listing deleted.")
        return redirect("dashboard")
    if room.status == RoomListing.Status.REMOVED:
        return HttpResponseForbidden("A moderator removed this listing.")
    if action == "remove-photo":
        get_object_or_404(room.images, pk=request.POST.get("photo")).delete()
        if room.status == RoomListing.Status.PUBLISHED and not room.images.exists():
            room.status = RoomListing.Status.DRAFT
            room.save(update_fields=["status", "updated_at"])
        return redirect("listing-edit", pk=pk)
    if action == "publish":
        if not request.user.email_verified_at or not room.images.exists():
            messages.error(request, "Verify your email and add a room photograph before publishing.")
            return redirect("room", pk=pk)
        room.status = RoomListing.Status.PUBLISHED
    elif action == "unpublish":
        room.status = RoomListing.Status.DRAFT
    else:
        return HttpResponseForbidden("Unknown listing action.")
    room.save(update_fields=["status", "updated_at"])
    messages.success(request, "Listing visibility updated.")
    return redirect("room", pk=pk)


