from django.conf import settings
from django.db import models
from core.models import Timestamped

User = settings.AUTH_USER_MODEL
REVIEW = [("pending", "Pending"), ("reviewed", "Reviewed"), ("dismissed", "Dismissed")]


class UserReport(Timestamped):
    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    subject = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    listing = models.ForeignKey("listings.RoomListing", on_delete=models.SET_NULL, null=True, blank=True)
    class Category(models.TextChoices):
        HARASSMENT = "harassment", "Harassment or aggression"
        FAKE = "fake", "Fake profile"
        SPAM = "spam", "Broker or spam"
        SAFETY = "safety", "Safety concern"

    category = models.CharField(max_length=16, choices=Category, default=Category.SAFETY)
    escalated = models.BooleanField(default=False, editable=False)
    reason = models.TextField(max_length=600)
    status = models.CharField(max_length=12, choices=REVIEW, default="pending", db_index=True)


class VerificationRequest(Timestamped):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    status = models.CharField(max_length=12, choices=REVIEW, default="pending")
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user"], condition=models.Q(status="pending"),
                                               name="one_pending_verification")]


class ModerationLog(Timestamped):
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=80)
    target_type = models.CharField(max_length=80)
    target_id = models.PositiveBigIntegerField()
