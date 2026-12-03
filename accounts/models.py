from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower


class User(AbstractUser):
    email = models.EmailField(unique=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    mobile_verified_at = models.DateTimeField(null=True, blank=True, editable=False)
    mobile_digest = models.CharField(max_length=64, null=True, unique=True, editable=False)
    mobile_suffix = models.CharField(max_length=4, blank=True, editable=False)
    is_demo = models.BooleanField(default=False, editable=False)

    class Meta:
        constraints = [models.UniqueConstraint(Lower("email"), name="unique_email_ignoring_case")]
