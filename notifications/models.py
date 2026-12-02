from django.conf import settings
from django.db import models
from core.models import Timestamped


class Notification(Timestamped):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    message = models.CharField(max_length=160)
    read = models.BooleanField(default=False)

    class Meta:
        indexes = [models.Index(fields=["recipient", "read", "-created_at"])]
