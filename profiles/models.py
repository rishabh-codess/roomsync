from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from core.models import Timestamped


class Profile(Timestamped):
    class Avatar(models.TextChoices):
        NEUTRAL = "neutral", "Neutral"
        MALE = "male", "Male"
        FEMALE = "female", "Female"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=80)
    age = models.PositiveSmallIntegerField(validators=[MinValueValidator(18), MaxValueValidator(120)])
    occupation = models.CharField(max_length=100)
    current_city = models.CharField(max_length=80)
    introduction = models.TextField(max_length=650)
    photo = models.ImageField(upload_to="profiles/", blank=True)
    avatar_style = models.CharField(max_length=7, choices=Avatar, default=Avatar.NEUTRAL, blank=True)
    discoverable = models.BooleanField(default=False, db_index=True)
    onboarded = models.BooleanField(default=False)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(age__gte=18, age__lte=120), name="adult_profile")]

    def __str__(self):
        return self.name


INTENTIONS = {
    "room": "Find a room", "roommate": "Find a roommate",
    "offer": "Fill a vacancy", "co-rent": "Rent together",
}
ROOM_TYPES = [("private", "Private room"), ("shared", "Shared room"), ("either", "Either")]
OCCUPANCIES = [("one", "One person"), ("two", "Two people"), ("either", "Either")]


class HousingPreference(Timestamped):
    profile = models.OneToOneField(Profile, on_delete=models.CASCADE, related_name="housing")
    location = models.ForeignKey("core.Location", on_delete=models.PROTECT)
    budget = models.PositiveIntegerField(db_index=True, validators=[MinValueValidator(1)])
    move_in = models.DateField(db_index=True, null=True, blank=True)
    room_type = models.CharField(max_length=12, choices=ROOM_TYPES, blank=True)
    occupancy = models.CharField(max_length=12, choices=OCCUPANCIES, blank=True)
    requirements = models.TextField(max_length=400, blank=True)
    intentions = models.JSONField(default=list)

    def intention_labels(self):
        return ", ".join(INTENTIONS[key] for key in self.intentions if key in INTENTIONS)


LIFESTYLE = {
    "sleep": ("Early riser", "Night owl", "Flexible"),
    "smoking": ("Smoke-free", "Outdoors only", "Flexible"),
    "drinking": ("Alcohol-free", "Occasionally", "Flexible"),
    "food": ("Vegetarian kitchen", "Mixed kitchen", "Flexible"),
    "cleanliness": ("Daily tidy-up", "Weekly routine", "Flexible"),
    "noise": ("Quiet home", "Social home", "Flexible"),
    "guests": ("Rare guests", "Regular guests", "Flexible"),
    "pets": ("Pet-free", "Pet-friendly", "Flexible"),
    "remote_work": ("Usually at home", "Usually on-site", "Hybrid"),
}


class LifestylePreference(Timestamped):
    profile = models.OneToOneField(Profile, on_delete=models.CASCADE, related_name="lifestyle")
    sleep = models.CharField(max_length=30, blank=True)
    smoking = models.CharField(max_length=30, blank=True)
    drinking = models.CharField(max_length=30, blank=True)
    food = models.CharField(max_length=30, blank=True)
    cleanliness = models.CharField(max_length=30, blank=True)
    noise = models.CharField(max_length=30, blank=True)
    guests = models.CharField(max_length=30, blank=True)
    pets = models.CharField(max_length=30, blank=True)
    remote_work = models.CharField("work from home", max_length=30, blank=True)
