from django.conf import settings
from django.http import FileResponse, Http404
from django.shortcuts import redirect
from django.views.decorators.http import require_safe
from listings.models import ListingImage, RoomListing
from profiles.models import Profile
from .query import people_for, rooms_for


@require_safe
def serve_image(request, name):
    viewer = request.user
    if name.startswith("profiles/"):
        owner = Profile.objects.filter(user=viewer, photo=name).exists() if viewer.is_authenticated else False
        allowed = owner or people_for(viewer).filter(photo=name).exists()
        field = Profile._meta.get_field("photo")
    elif name.startswith("rooms/"):
        owner = ListingImage.objects.filter(listing__owner=viewer, image=name).exclude(
            listing__status=RoomListing.Status.REMOVED).exists() if viewer.is_authenticated else False
        allowed = owner or ListingImage.objects.filter(listing__in=rooms_for(viewer), image=name).exists()
        field = ListingImage._meta.get_field("image")
    else:
        raise Http404
    if not allowed:
        raise Http404
    if settings.USE_CLOUD_MEDIA:
        response = redirect(field.storage.url(name, expire=60))
    else:
        try:
            response = FileResponse(field.storage.open(name), content_type="image/jpeg")
        except FileNotFoundError as exc:
            raise Http404 from exc
    response["Cache-Control"] = "private, no-store"
    return response
