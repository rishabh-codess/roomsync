from django.conf import settings
from django.db import models
from core.models import Timestamped

User = settings.AUTH_USER_MODEL


class SavedProfile(Timestamped):
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    profile = models.ForeignKey("profiles.Profile", on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["owner", "profile"], name="unique_saved_profile")]


class SavedListing(Timestamped):
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    listing = models.ForeignKey("listings.RoomListing", on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["owner", "listing"], name="unique_saved_listing")]


class ConnectionRequest(Timestamped):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"
        CLOSED = "closed", "Closed"

    low_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    high_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_connections")
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_connections")
    status = models.CharField(max_length=12, choices=Status, default=Status.PENDING)
    sender_shares = models.BooleanField(default=False)
    recipient_shares = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["low_user", "high_user"], name="unique_connection_pair"),
            models.CheckConstraint(condition=models.Q(low_user__lt=models.F("high_user")), name="ordered_connection_pair"),
            models.CheckConstraint(condition=(
                models.Q(sender=models.F("low_user"), recipient=models.F("high_user")) |
                models.Q(sender=models.F("high_user"), recipient=models.F("low_user"))
            ), name="connection_endpoints_match_pair"),
        ]


class BlockedUser(Timestamped):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocks")
    blocked = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocked_by")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "blocked"], name="unique_block"),
            models.CheckConstraint(condition=~models.Q(owner=models.F("blocked")), name="no_self_block"),
        ]
