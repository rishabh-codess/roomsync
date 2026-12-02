from django.db.models import Prefetch, Q
from connections.models import BlockedUser
from listings.models import ListingImage, RoomListing
from profiles.models import Profile


def blocked_ids(user):
    if not user.is_authenticated:
        return []
    sent = BlockedUser.objects.filter(owner=user).values("blocked_id")
    received = BlockedUser.objects.filter(blocked=user).values("owner_id")
    return sent.union(received)


def people_for(user):
    profiles = Profile.objects.filter(discoverable=True, onboarded=True, user__is_active=True,
                                      user__email_verified_at__isnull=False)
    return profiles.exclude(user_id__in=blocked_ids(user)).select_related("user", "housing__location", "lifestyle")


def rooms_for(user):
    return RoomListing.objects.filter(status=RoomListing.Status.PUBLISHED, owner__is_active=True,
                                      owner__email_verified_at__isnull=False).exclude(
        owner_id__in=blocked_ids(user)
    ).select_related("location", "owner").prefetch_related(Prefetch("images", queryset=ListingImage.objects.all()))


def location_filter(queryset, term, field):
    if term:
        return queryset.filter(Q(**{f"{field}__city__icontains": term}) |
                               Q(**{f"{field}__locality__icontains": term}))
    return queryset
