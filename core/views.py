from django import forms
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import DatabaseError, connection
from django.db.models import F, Q, Value
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from connections.models import ConnectionRequest, SavedListing, SavedProfile
from matching.engine import compatibility
from notifications.models import Notification
from profiles.models import LIFESTYLE
from .query import blocked_ids, location_filter, people_for, rooms_for


class SearchForm(forms.Form):
    location = forms.CharField(required=False, max_length=100, widget=forms.TextInput(attrs={"placeholder": "Locality or city"}))
    budget = forms.IntegerField(label="Maximum monthly budget (₹)", required=False, min_value=1, max_value=10000000)
    move_in = forms.DateField(label="Available by", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    sort = forms.ChoiceField(required=False, choices=[("", "Recommended"), ("new", "Newest"), ("price", "Lowest budget")])
    catalog = forms.ChoiceField(required=False, label="Results to show", choices=[
        ("", "Live and demo"), ("live", "Live only"), ("demo", "Demo only"),
    ])

    def __init__(self, *args, people=False, **kwargs):
        super().__init__(*args, **kwargs)
        if people:
            self.fields["occupation"] = forms.CharField(required=False, max_length=100)
            for key, choices in LIFESTYLE.items():
                self.fields[key] = forms.ChoiceField(required=False, label=key.replace("_", " ").title(),
                                                     choices=[("", "Any"), *[(x, x) for x in choices]])


def viewer_profile(user):
    return getattr(user, "profile", None) if user.is_authenticated else None


def home(request):
    return render(request, "home.html", {
        "rooms": rooms_for(request.user).order_by("-created_at")[:3],
        "people": people_for(request.user).exclude(user_id=request.user.pk).order_by("-created_at")[:3],
    })


def filtered_results(user, params, *, people=False, paying_guest=None):
    if people:
        queryset = location_filter(people_for(user).exclude(user_id=user.pk),
                                   params.get("location"), "housing__location")
        if params.get("occupation"):
            queryset = queryset.filter(occupation__icontains=params["occupation"])
        for field in LIFESTYLE:
            if params.get(field):
                queryset = queryset.filter(**{f"lifestyle__{field}": params[field]})
        cost, available = "housing__budget", "housing__move_in"
    else:
        queryset = location_filter(rooms_for(user), params.get("location"), "location")
        if paying_guest is True:
            queryset = queryset.filter(room_type="pg")
        elif paying_guest is False:
            queryset = queryset.exclude(room_type="pg")
        cost, available = "rent", "available_from"
    if params.get("catalog"):
        account_field = "user__is_demo" if people else "owner__is_demo"
        queryset = queryset.filter(**{account_field: params["catalog"] == "demo"})
    if params.get("budget"):
        queryset = queryset.filter(**{f"{cost}__lte": params["budget"]})
    if params.get("move_in"):
        queryset = queryset.filter(**{f"{available}__lte": params["move_in"]})
    return queryset, cost


def mixed_results(request, params):
    rooms, room_cost = filtered_results(request.user, params)
    people, person_cost = filtered_results(request.user, params, people=True)
    room_refs = rooms.order_by().values("pk", "created_at", cost=F(room_cost), kind=Value("room"))
    person_refs = people.order_by().values("pk", "created_at", cost=F(person_cost), kind=Value("person"))
    sort = "cost" if params.get("sort") == "price" else "-created_at"
    page = Paginator(room_refs.union(person_refs, all=True).order_by(sort, "kind", "pk"), 12).get_page(request.GET.get("page"))
    references = list(page)
    room_by_id = rooms.in_bulk([row["pk"] for row in references if row["kind"] == "room"])
    person_by_id = people.in_bulk([row["pk"] for row in references if row["kind"] == "person"])
    page.object_list = [
        {"kind": row["kind"], "item": (room_by_id if row["kind"] == "room" else person_by_id).get(row["pk"])}
        for row in references
    ]
    return page


DISCOVERY_TABS = (
    ("all", "All listings", "explore"), ("rooms", "Rooms", "rooms"),
    ("people", "Roommates", "people"), ("pg", "Paying guests", "pg"),
)


def discover(request, mode="rooms"):
    people = mode == "people"
    form = SearchForm(request.GET, people=people)
    if not people:
        form.fields["sort"].choices = [("", "Default order"), ("new", "Newest"), ("price", "Lowest budget")]
    form.is_valid()
    params = form.cleaned_data
    current = viewer_profile(request.user) if people else None
    ranked = bool(current and not params.get("sort"))
    if mode == "all":
        page = mixed_results(request, params)
    else:
        queryset, cost = filtered_results(request.user, params, people=people, paying_guest=mode == "pg")
        queryset = queryset.order_by(cost if params.get("sort") == "price" else "-created_at", "pk")
        if ranked:
            candidates = list(queryset[:500])
            for person in candidates:
                person.match = compatibility(current, person)
            queryset = sorted(candidates, key=lambda item: item.match.score if item.match.score is not None else -1, reverse=True)
        page = Paginator(queryset, 12).get_page(request.GET.get("page"))
        if current and not ranked:
            for person in page:
                person.match = compatibility(current, person)
    lifestyle_fields = [form[name] for name in ("occupation", *LIFESTYLE)] if people else []
    return render(request, "discover.html", {
        "form": form, "page": page, "mode": mode, "ranked": ranked, "tabs": DISCOVERY_TABS,
        "title": {"all": "Explore shared living", "rooms": "Find a room",
                  "people": "Find a roommate", "pg": "Find a paying guest room"}[mode],
        "lifestyle_fields": lifestyle_fields,
        "filters_open": bool(form.errors or params.get("move_in") or params.get("catalog")),
        "lifestyle_open": any(params.get(field.name) for field in lifestyle_fields),
        "clear_route": next(route for key, _, route in DISCOVERY_TABS if key == mode),
    })


def person(request, pk):
    profile = get_object_or_404(people_for(request.user), pk=pk)
    current = viewer_profile(request.user)
    routines = getattr(profile, "lifestyle", None)
    lifestyle = [(key.replace("_", " ").title(), getattr(routines, key))
                 for key in LIFESTYLE if routines and getattr(routines, key)]
    return render(request, "person.html", {"person": profile, "lifestyle": lifestyle,
        "match": compatibility(current, profile) if current and current != profile else None,
        "saved": request.user.is_authenticated and SavedProfile.objects.filter(owner=request.user, profile=profile).exists(),
    })


@login_required
def dashboard(request):
    user = request.user
    profile = viewer_profile(user)
    people = people_for(user).exclude(user=user)
    rooms = rooms_for(user).exclude(owner=user)
    housing = getattr(profile, "housing", None)
    if housing:
        rooms = rooms.filter(location__city=housing.location.city, rent__lte=housing.budget).order_by("rent")
    recommended = []
    if profile and profile.onboarded:
        for candidate in people.order_by("-created_at")[:300]:
            candidate.match = compatibility(profile, candidate)
            recommended.append(candidate)
        recommended.sort(key=lambda item: item.match.score if item.match.score is not None else -1, reverse=True)
    history = ConnectionRequest.objects.filter(Q(sender=user) | Q(recipient=user)).exclude(
        Q(sender_id__in=blocked_ids(user)) | Q(recipient_id__in=blocked_ids(user))
    ).filter(sender__is_active=True, recipient__is_active=True).select_related("sender__profile", "recipient__profile").order_by("-updated_at")
    return render(request, "dashboard.html", {
        "profile": profile, "completion": (100 if profile.onboarded else 66 if housing else 33) if profile else 0,
        "rooms": rooms[:3], "people": recommended[:3],
        "listings": user.roomlisting_set.select_related("location").order_by("-created_at"),
        "saved_people": people.filter(savedprofile__owner=user),
        "saved_rooms": rooms_for(user).filter(savedlisting__owner=user),
        "sent": history.filter(sender=user), "received": history.filter(recipient=user),
        "notifications": Notification.objects.filter(recipient=user).order_by("-created_at")[:20],
    })


@login_required
@require_POST
def read_notifications(request):
    Notification.objects.filter(recipient=request.user, read=False).update(read=True)
    return redirect("dashboard")


@require_GET
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


