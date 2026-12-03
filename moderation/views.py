from django import forms
from django.contrib.auth import get_user_model
from django.db import transaction
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from core.query import people_for, rooms_for
from core.security import rate_limit
from .models import ModerationLog, UserReport, VerificationRequest


class ReportForm(forms.ModelForm):
    class Meta:
        model = UserReport
        fields = ["category", "reason"]


@login_required
@rate_limit("reports", 6)
def report(request, kind, pk):
    listing = None
    if kind == "room":
        listing = get_object_or_404(rooms_for(request.user).exclude(owner=request.user), pk=pk)
        subject = listing.owner
    else:
        subject = get_object_or_404(people_for(request.user).exclude(user=request.user), pk=pk).user
    form = ReportForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        record = form.save(commit=False)
        record.reporter, record.subject, record.listing = request.user, subject, listing
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=subject.pk)
            pending = UserReport.objects.filter(subject=subject, status="pending")
            record.save()
            if pending.values("reporter_id").distinct().count() >= 3 and pending.filter(escalated=False).exists():
                pending.update(escalated=True)
                ModerationLog.objects.create(actor=None, action="report_threshold_review",
                                             target_type="moderation.userreport", target_id=record.pk)
        messages.success(request, "Report sent to the moderation team.")
        return redirect("room" if listing else "person", pk=pk)
    return render(request, "form.html", {"title": "Report a safety concern", "form": form, "submit": "Send report"})


@login_required
@require_POST
@rate_limit("verification-review", 3)
def request_review(request):
    VerificationRequest.objects.get_or_create(user=request.user, status="pending")
    messages.success(request, "Your verification review request is queued.")
    return redirect("settings")
