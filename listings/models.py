from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from core.models import Timestamped
from profiles.models import OCCUPANCIES, ROOM_TYPES


class Amenity(Timestamped):
    name = models.CharField(max_length=70, unique=True)

    class Meta:
        verbose_name_plural = "amenities"
        ordering = ["name"]

    def __str__(self):
        return self.name


class RoomListing(Timestamped):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        REMOVED = "removed", "Removed by moderation"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=2000)
    location = models.ForeignKey("core.Location", on_delete=models.PROTECT)
    rent = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    deposit = models.PositiveIntegerField(default=0)
    room_type = models.CharField(max_length=12, choices=[*ROOM_TYPES[:2], ("pg", "Paying guest")])
    furnishing = models.CharField(max_length=14, choices=[
        ("unfurnished", "Unfurnished"), ("partial", "Partly furnished"), ("furnished", "Furnished"),
    ])
    amenities = models.ManyToManyField(Amenity, blank=True)
    occupancy = models.CharField(max_length=12, choices=OCCUPANCIES[:2])
    available_from = models.DateField()
    house_rules = models.TextField(max_length=650, blank=True)
    status = models.CharField(max_length=12, choices=Status, default=Status.DRAFT)

    class Meta:
        indexes = [models.Index(fields=["status", "location", "rent"])]
        constraints = [models.CheckConstraint(condition=models.Q(rent__gt=0), name="positive_listing_rent")]

    def __str__(self):
        return self.title


class ListingImage(Timestamped):
    listing = models.ForeignKey(RoomListing, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="rooms/")

    class Meta:
        ordering = ["pk"]
