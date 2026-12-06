from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from core.security import rate_limit
from .forms import HousingForm, LifestyleForm, ProfileForm


@login_required
@rate_limit("onboarding", 30)
def onboarding(request, step=1):
    profile = getattr(request.user, "profile", None)
    if step > 1 and profile is None:
        return redirect("onboarding", step=1)
    if step > 2 and not hasattr(profile, "housing"):
        return redirect("onboarding", step=2)
    options = {
        1: (ProfileForm, profile, "Introduce yourself"),
        2: (HousingForm, getattr(profile, "housing", None), "What are you looking for?"),
        3: (LifestyleForm, getattr(profile, "lifestyle", None), "How do you like to live?"),
    }
    if step not in options:
        return redirect("onboarding", step=1)
    form_type, instance, title = options[step]
    form = form_type(request.POST if request.method == "POST" else None, request.FILES if request.method == "POST" else None, instance=instance)
    if form.is_valid():
        record = form.save(commit=False)
        if step == 1:
            record.user = request.user
        else:
            record.profile = profile
        record.save()
        if step == 3:
            if not profile.onboarded:
                profile.onboarded = True
                profile.discoverable = True
                profile.save(update_fields=["onboarded", "discoverable", "updated_at"])
            messages.success(request, "Your profile has been updated.")
            return redirect("dashboard")
        return redirect("onboarding", step=step + 1)
    return render(request, "housing_editor.html", {"form": form, "title": title, "step": step,
                                          "submit": "Continue" if step < 3 else "Save profile"})

