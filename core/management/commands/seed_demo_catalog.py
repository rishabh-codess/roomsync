from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import Location
from listings.models import Amenity, RoomListing
from profiles.models import HousingPreference, LifestylePreference, Profile


# City, locality, fictional member, occupation, listing, rent, budget, days until available.
SAMPLES = (
    ("New Delhi", "Saket", "Anaya Mehta", "Product Designer", "Quiet private room near Saket Metro", 14500, 17500, 3),
    ("New Delhi", "Saket", "Kunal Arora", "Software Engineer", "Furnished room with a balcony", 18500, 19500, 10),
    ("New Delhi", "Saket", "Rhea Jain", "Teacher", "Large room in a two-bedroom flat", 23500, 24000, 21),
    ("New Delhi", "Hauz Khas", "Vivaan Shah", "Research Analyst", "Private room in a shared flat", 22000, 20500, 8),
    ("New Delhi", "Lajpat Nagar", "Meera Sethi", "Graphic Designer", "Shared room near the market", 9800, 12500, 5),
    ("New Delhi", "Dwarka", "Arjun Rao", "Accountant", "Partly furnished room in Dwarka", 12500, 15000, 12),
    ("Gurugram", "DLF Phase 3", "Tara Menon", "Software Engineer", "Furnished room near Cyber City", 21000, 23000, 6),
    ("Gurugram", "Sector 43", "Dev Bansal", "Consultant", "Private room near the Rapid Metro", 18000, 20000, 17),
    ("Noida", "Sector 18", "Ishita Bose", "Marketing Associate", "Compact furnished room in Sector 18", 16000, 18000, 4),
    ("Noida", "Sector 62", "Kabir Das", "Data Analyst", "Shared room near Sector 62 Metro", 11500, 13000, 14),
    ("Ghaziabad", "Indirapuram", "Naina Gill", "Writer", "Private room with kitchen access", 10500, 12000, 11),
    ("Faridabad", "Sector 15", "Rohan Verma", "Teacher", "Partly furnished room in Sector 15", 9500, 11000, 18),
)

PAYING_GUEST_SAMPLES = (
    ("New Delhi", "Saket", "Saket paying guest room with Wi-Fi", 12500, 7),
    ("Gurugram", "DLF Phase 3", "Paying guest room near Cyber City", 15500, 10),
    ("Noida", "Sector 18", "Furnished paying guest room near Sector 18", 13500, 15),
)

DEMO_AVATARS = (
    "female", "male", "female", "male", "female", "male",
    "female", "male", "female", "male", "female", "male",
)

class Command(BaseCommand):
    help = "Add clearly labeled fictional rooms and roommate profiles for testing discovery."

    @transaction.atomic
    def handle(self, *args, **options):
        user_model = get_user_model()
        today = timezone.localdate()
        amenities = {amenity.name: amenity for amenity in Amenity.objects.all()}
        for index, (city, area, name, occupation, title, rent, budget, days) in enumerate(SAMPLES, start=1):
            username = f"roomsync_catalog_demo_{index:02d}"
            user, _ = user_model.objects.get_or_create(
                username=username,
                defaults={
                    "email": f"{username}@roomsync.invalid",
                    "password": make_password(None),
                    "is_demo": True,
                },
            )
            if not user.is_demo or user.has_usable_password():
                raise CommandError(f"Reserved demo account is already in use: {username}")

            location = Location.objects.get(city=city, locality=area)
            available = today + timedelta(days=days)
            shared = index in {5, 10}
            room_type = "shared" if shared else "private"
            occupancy = "two" if shared else "one"
            avatar_style = DEMO_AVATARS[index - 1]
            profile, _ = Profile.objects.get_or_create(user=user, defaults={
                "name": name, "age": 23 + index % 9, "occupation": occupation, "current_city": city,
                "introduction": f"Fictional {occupation.lower()} looking for a home around {area}.",
                "discoverable": True, "onboarded": True, "avatar_style": avatar_style,
            })
            Profile.objects.filter(pk=profile.pk, avatar_style=Profile.Avatar.NEUTRAL).update(avatar_style=avatar_style)
            HousingPreference.objects.get_or_create(profile=profile, defaults={
                "location": location, "budget": budget, "move_in": available,
                "room_type": room_type, "occupancy": occupancy,
                "intentions": ["room", "co-rent"] if shared else ["roommate"],
                "requirements": "Would like kitchen access and a predictable cleaning routine.",
            })
            LifestylePreference.objects.get_or_create(profile=profile, defaults={
                "sleep": ("Early riser", "Night owl", "Flexible")[(index - 1) % 3],
                "smoking": "Smoke-free" if index % 3 else "Outdoors only",
                "cleanliness": "Daily tidy-up" if index % 2 else "Weekly routine",
                "food": "Vegetarian kitchen" if index % 4 == 1 else "Mixed kitchen",
                "pets": "Pet-friendly" if index % 3 else "Pet-free",
            })
            room, created = RoomListing.objects.get_or_create(owner=user, title=title, defaults={
                "description": f"An example of a {room_type} room in {area} with access to a shared kitchen.",
                "location": location, "rent": rent, "deposit": rent,
                "room_type": room_type, "occupancy": occupancy,
                "furnishing": "furnished" if index % 3 else "partial",
                "available_from": available, "house_rules": "Keep the shared kitchen tidy.",
                "status": RoomListing.Status.PUBLISHED,
            })
            if created:
                room.amenities.set(amenities[key] for key in ("Kitchen access", "Wi-Fi"))

        for index, (city, area, title, rent, days) in enumerate(PAYING_GUEST_SAMPLES, start=1):
            owner = user_model.objects.get(username=f"roomsync_catalog_demo_{index:02d}", is_demo=True)
            room, created = RoomListing.objects.get_or_create(owner=owner, title=title, defaults={
                "description": f"Fictional example of a furnished paying guest room in {area}.",
                "location": Location.objects.get(city=city, locality=area),
                "rent": rent, "deposit": rent, "room_type": "pg", "occupancy": "one",
                "furnishing": "furnished", "available_from": today + timedelta(days=days),
                "status": RoomListing.Status.PUBLISHED,
            })
            if created:
                room.amenities.add(amenities["Wi-Fi"])

        self.stdout.write(self.style.SUCCESS(
            f"Demo catalog ready: {len(SAMPLES) + len(PAYING_GUEST_SAMPLES)} listings and {len(SAMPLES)} profiles."
        ))
