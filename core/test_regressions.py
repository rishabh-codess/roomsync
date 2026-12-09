"""Each named scenario is independently discoverable by the Django test runner."""
from datetime import date
from functools import wraps

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from connections.models import BlockedUser, ConnectionRequest
from core.models import Location
from listings.models import RoomListing
from notifications.models import Notification
from profiles.models import HousingPreference, Profile


def scenarios(check, rows):
    """Attach readable test methods so an individual failing case can be rerun."""
    def decorate(cls):
        for name, *arguments in rows:
            @wraps(check)
            def test(self, args=tuple(arguments)):
                check(self, *args)
            setattr(cls, "test_" + name, test)
        return cls
    return decorate


class Members(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user("owner", "owner@example.test", email_verified_at=timezone.now())
        cls.viewer = users.create_user("viewer", "viewer@example.test", email_verified_at=timezone.now())
        cls.locality = Location.objects.get(city="New Delhi", locality="Saket")
        cls.profile = Profile.objects.create(user=cls.owner, name="Test Resident", age=25,
            occupation="Teacher", current_city="Delhi", introduction="Looking for a room.",
            onboarded=True, discoverable=True)
        HousingPreference.objects.create(profile=cls.profile, location=cls.locality, budget=12000)
        cls.room = RoomListing.objects.create(owner=cls.owner, title="Test Balcony Room",
            description="One private bedroom.", location=cls.locality, rent=14000, deposit=0,
            room_type="private", furnishing="partial", occupancy="one",
            available_from=date(2027, 1, 1), status=RoomListing.Status.PUBLISHED)


def check_editor(self, editor, field, value, valid):
    self.client.force_login(self.owner)
    routes = {"room": reverse("listing-new"), "profile": reverse("onboarding", args=[1]),
              "housing": reverse("onboarding", args=[2]), "lifestyle": reverse("onboarding", args=[3])}
    defaults = {
        "room": {"title": "A sunny room", "description": "A quiet place", "location": self.locality.pk,
                 "rent": 12000, "deposit": 5000, "room_type": "private", "furnishing": "partial",
                 "occupancy": "one", "available_from": "2027-01-01"},
        "profile": {"name": "Taylor", "age": 25, "occupation": "Teacher",
                    "current_city": "Delhi", "introduction": "Looking for a room."},
        "housing": {"intentions": ["room"], "location": self.locality.pk, "budget": 12000},
        "lifestyle": {},
    }
    response = self.client.post(routes[editor], {**defaults[editor], field: value})
    if valid:
        self.assertEqual(response.status_code, 302)
        if editor == "room":
            record = RoomListing.objects.exclude(pk=self.room.pk).get()
        else:
            profile = Profile.objects.get(pk=self.profile.pk)
            record = profile if editor == "profile" else getattr(profile, editor)
        self.assertEqual(getattr(record, field), value)
    else:
        self.assertEqual(response.status_code, 200)
        self.assertIn(field, response.context["form"].errors)
        self.assertEqual(RoomListing.objects.count(), 1)


@scenarios(check_editor, [
    ("room_missing_title", "room", "title", "", False),
    ("room_title_too_long", "room", "title", "x" * 121, False),
    ("room_description_limit", "room", "description", "x" * 2000, True),
    ("room_description_too_long", "room", "description", "x" * 2001, False),
    ("room_minimum_rent", "room", "rent", 1, True),
    ("room_zero_rent", "room", "rent", 0, False),
    ("room_fractional_rent", "room", "rent", "12.50", False),
    ("room_no_deposit", "room", "deposit", 0, True),
    ("room_negative_deposit", "room", "deposit", -1, False),
    ("room_pg_type", "room", "room_type", "pg", True),
    ("room_either_type", "room", "room_type", "either", False),
    ("room_unknown_furnishing", "room", "furnishing", "unknown", False),
    ("room_two_occupants", "room", "occupancy", "two", True),
    ("room_invalid_occupancy", "room", "occupancy", "either", False),
    ("room_unknown_locality", "room", "location", 999999, False),
    ("room_missing_availability", "room", "available_from", "", False),
    ("room_invalid_calendar_date", "room", "available_from", "2027-02-29", False),
    ("room_unknown_amenity", "room", "amenities", [999999], False),
    ("room_rules_too_long", "room", "house_rules", "x" * 651, False),
    ("profile_age_eighteen", "profile", "age", 18, True),
    ("profile_underage", "profile", "age", 17, False),
    ("profile_max_age", "profile", "age", 120, True),
    ("profile_above_max_age", "profile", "age", 121, False),
    ("profile_blank_name", "profile", "name", " ", False),
    ("profile_name_limit", "profile", "name", "x" * 80, True),
    ("profile_name_too_long", "profile", "name", "x" * 81, False),
    ("profile_missing_city", "profile", "current_city", "", False),
    ("profile_missing_occupation", "profile", "occupation", "", False),
    ("profile_intro_too_long", "profile", "introduction", "x" * 651, False),
    ("profile_male_avatar", "profile", "avatar_style", "male", True),
    ("profile_neutral_avatar", "profile", "avatar_style", "neutral", True),
    ("profile_invalid_avatar", "profile", "avatar_style", "unlisted", False),
    ("housing_minimum_budget", "housing", "budget", 1, True),
    ("housing_zero_budget", "housing", "budget", 0, False),
    ("housing_no_intention", "housing", "intentions", [], False),
    ("housing_invalid_intention", "housing", "intentions", ["buy"], False),
    ("housing_multiple_intentions", "housing", "intentions", ["room", "co-rent"], True),
    ("housing_either_room", "housing", "room_type", "either", True),
    ("housing_either_occupancy", "housing", "occupancy", "either", True),
    ("housing_unknown_location", "housing", "location", 999999, False),
    ("housing_invalid_move_in", "housing", "move_in", "tomorrow", False),
    ("housing_requirements_too_long", "housing", "requirements", "x" * 401, False),
    ("lifestyle_no_sleep_preference", "lifestyle", "sleep", "", True),
    ("lifestyle_hybrid_work", "lifestyle", "remote_work", "Hybrid", True),
    ("lifestyle_unknown_work_schedule", "lifestyle", "remote_work", "Flexible", False),
    ("lifestyle_flexible_smoking", "lifestyle", "smoking", "Flexible", True),
])
class EditorTests(Members):
    pass


def check_visibility(self, kind, state, visible):
    self.client.force_login(self.viewer)
    if state == "blocked_owner":
        BlockedUser.objects.create(owner=self.viewer, blocked=self.owner)
    elif state == "blocked_viewer":
        BlockedUser.objects.create(owner=self.owner, blocked=self.viewer)
    elif state in ("inactive", "unverified", "demo"):
        self.owner.email_verified_at = None if state != "inactive" else self.owner.email_verified_at
        self.owner.is_demo = state == "demo"
        self.owner.is_active = state != "inactive"
        self.owner.save()
    elif state in ("hidden", "incomplete"):
        setattr(self.profile, "discoverable" if state == "hidden" else "onboarded", False)
        self.profile.save()
    elif state in ("draft", "removed"):
        self.room.status = state
        self.room.save()
    profile = kind == "profile"
    pk = self.profile.pk if profile else self.room.pk
    label = self.profile.name if profile else self.room.title
    detail = self.client.get(reverse("person" if profile else "room", args=[pk]))
    self.assertEqual(detail.status_code, 200 if visible else 404)
    search = self.client.get(reverse("people" if profile else "rooms"))
    if visible:
        self.assertContains(search, label)
    else:
        self.assertNotContains(search, label)


@scenarios(check_visibility, [
    (f"{kind}_{state}", kind, state, state in ("verified", "demo"))
    for kind, extra in [("room", ("draft", "removed")), ("profile", ("hidden", "incomplete"))]
    for state in ("verified", "unverified", "demo", "inactive", "blocked_owner", "blocked_viewer", *extra)
])
class VisibilityTests(Members):
    pass


def check_transition(self, initial, actor, action, expected):
    item = ConnectionRequest.objects.create(sender=self.owner, recipient=self.viewer,
        low_user_id=min(self.owner.pk, self.viewer.pk), high_user_id=max(self.owner.pk, self.viewer.pk),
        status=initial, sender_shares=action == "revoke", recipient_shares=action == "revoke")
    sender = actor == "sender"
    self.client.force_login(self.owner if sender else self.viewer)
    response = self.client.post(reverse("connection-action", args=[item.pk, action]))
    item.refresh_from_db()
    allowed = expected is not None
    self.assertEqual(response.status_code, 302 if allowed else 403)
    self.assertEqual(item.status, expected or initial)
    for is_actor, shared in [(sender, item.sender_shares), (not sender, item.recipient_shares)]:
        initial_consent = action == "revoke"
        self.assertEqual(shared, action == "share" if allowed and is_actor else initial_consent)
    notify = allowed and action in ("withdraw", "accept", "reject")
    self.assertEqual(list(Notification.objects.values_list("recipient_id", flat=True)),
                     [self.viewer.pk if sender else self.owner.pk] if notify else [])


@scenarios(check_transition, [
    (f"{initial}_{actor}_{action}", initial, actor, action, result)
    for initial, actor, outcomes in [
        ("pending", "sender", {"withdraw": "withdrawn", "accept": None, "reject": None, "share": None}),
        ("pending", "recipient", {"accept": "accepted", "reject": "rejected", "withdraw": None, "share": None}),
        ("accepted", "sender", {"share": "accepted", "revoke": "accepted", "withdraw": None}),
        ("accepted", "recipient", {"share": "accepted", "revoke": "accepted", "reject": None}),
        ("withdrawn", "recipient", {"accept": None, "share": None}),
        ("rejected", "sender", {"share": None, "withdraw": None}),
        ("closed", "recipient", {"accept": None, "share": None}),
    ] for action, result in outcomes.items()
])
class ConnectionTests(Members):
    pass


def check_filter(self, route, params, expected):
    response = self.client.get(reverse(route), params)
    self.assertEqual(response.status_code, 200)
    self.assertEqual(response.context["page"].paginator.count, expected)


@scenarios(check_filter, [
    ("room_budget_equal", "rooms", {"budget": 14000}, 1),
    ("room_budget_below", "rooms", {"budget": 13999}, 0),
    ("profile_budget_equal", "people", {"budget": 12000}, 1),
    ("profile_budget_below", "people", {"budget": 11999}, 0),
    ("room_available_on_date", "rooms", {"move_in": "2027-01-01"}, 1),
    ("room_unavailable_day_before", "rooms", {"move_in": "2026-12-31"}, 0),
    ("profile_missing_move_in", "people", {"move_in": "2027-01-01"}, 0),
    ("room_city_country", "rooms", {"location": "Delhi, India"}, 1),
    ("profile_locality_case_insensitive", "people", {"location": "SAKET"}, 1),
    ("room_wrong_city", "rooms", {"location": "Mumbai"}, 0),
    ("profile_partial_occupation", "people", {"occupation": "teach"}, 1),
    ("profile_other_occupation", "people", {"occupation": "driver"}, 0),
    ("profile_unknown_sleep_preference", "people", {"sleep": "Night owl"}, 0),
    ("pg_excludes_private", "pg", {}, 0),
    ("explore_both_kinds", "explore", {}, 2),
    ("explore_budget_excludes_room", "explore", {"budget": 13000}, 1),
    ("explore_demo_only", "explore", {"catalog": "demo"}, 0),
    ("explore_live_only", "explore", {"catalog": "live"}, 2),
    ("explore_combined_filters", "explore", {"budget": 13000, "location": "Mumbai"}, 0),
    ("rooms_demo_only", "rooms", {"catalog": "demo"}, 0),
    ("profiles_live_only", "people", {"catalog": "live"}, 1),
])
class DiscoveryTests(Members):
    pass
