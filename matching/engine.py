from dataclasses import dataclass
from django.conf import settings
from profiles.models import LIFESTYLE

DEFAULT_WEIGHTS = {"budget": 25, "location": 25, "lifestyle": 30, "move_in": 10, "room": 10}


@dataclass(frozen=True)
class Match:
    score: int | None
    breakdown: dict
    explanations: tuple


def compatibility(left, right, weights=None):
    weights = weights if weights is not None else getattr(settings, "MATCH_WEIGHTS", DEFAULT_WEIGHTS)
    a, b = getattr(left, "housing", None), getattr(right, "housing", None)
    scores, reasons = {}, []
    if a and b:
        if a.budget and b.budget:
            scores["budget"] = min(a.budget, b.budget) / max(a.budget, b.budget)
            if scores["budget"] >= .8:
                reasons.append("Similar rental budget")
        if a.location_id and b.location_id:
            same_area = a.location_id == b.location_id
            same_city = a.location.city.casefold() == b.location.city.casefold()
            scores["location"] = 1 if same_area else .5 if same_city else 0
            if same_area or same_city:
                reasons.append("Matching preferred locality" if same_area else "Looking in the same city")
        if a.move_in and b.move_in:
            days = abs((a.move_in - b.move_in).days)
            scores["move_in"] = max(0, 1 - days / 60)
            if days <= 14:
                reasons.append("Similar move-in dates")
        room = [x == y or "either" in (x, y) for x, y in (
            (a.room_type, b.room_type), (a.occupancy, b.occupancy)
        ) if x and y]
        if room:
            scores["room"] = sum(room) / len(room)
            if all(room):
                reasons.append("Compatible room and occupancy preferences")
    a, b = getattr(left, "lifestyle", None), getattr(right, "lifestyle", None)
    if a and b:
        answers = []
        for field in LIFESTYLE:
            x, y = getattr(a, field), getattr(b, field)
            if not x or not y:
                continue
            aligned = x == y or "Flexible" in (x, y)
            answers.append(aligned)
            if aligned and field in {"sleep", "cleanliness"}:
                reasons.append({"sleep": "Compatible sleeping schedules",
                                "cleanliness": "Similar cleanliness preferences"}[field])
        if answers:
            scores["lifestyle"] = sum(answers) / len(answers)
    denominator = sum(weights.get(key, 0) for key in scores)
    total = round(100 * sum(value * weights.get(key, 0) for key, value in scores.items()) / denominator) if denominator else None
    return Match(total, {key.replace("_", " ").title(): round(value * 100) for key, value in scores.items()}, tuple(reasons))
