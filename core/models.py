from django.db import models


class Timestamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Location(Timestamped):
    city = models.CharField(max_length=80, db_index=True)
    locality = models.CharField(max_length=100)

    class Meta:
        ordering = ["city", "locality"]
        constraints = [models.UniqueConstraint(fields=["city", "locality"], name="unique_locality_in_city")]

    def __str__(self):
        return f"{self.locality}, {self.city}"


class PendingMediaDeletion(models.Model):
    name = models.CharField(max_length=512, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)


class RateBucket(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    window = models.DateTimeField(db_index=True)
    count = models.PositiveIntegerField(default=0)
