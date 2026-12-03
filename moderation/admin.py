from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.db import transaction
from accounts.models import User
from core.models import Location
from listings.models import Amenity, ListingImage, RoomListing
from profiles.models import Profile
from .models import ModerationLog, UserReport, VerificationRequest


class AuditAdmin:
    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            super().save_model(request, obj, form, change)
            ModerationLog.objects.create(actor=request.user, action="updated" if change else "created",
                                         target_type=obj._meta.label, target_id=obj.pk)

    def delete_model(self, request, obj):
        self.record_deletions(request, type(obj).objects.filter(pk=obj.pk))
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        with transaction.atomic():
            self.record_deletions(request, queryset)
            super().delete_queryset(request, queryset)

    @staticmethod
    def record_deletions(request, queryset):
        ModerationLog.objects.bulk_create([
            ModerationLog(actor=request.user, action="deleted", target_type=queryset.model._meta.label, target_id=pk)
            for pk in queryset.values_list("pk", flat=True)
        ])


@admin.register(User)
class MemberAdmin(AuditAdmin, UserAdmin):
    readonly_fields = (*UserAdmin.readonly_fields, "email_verified_at")
    fieldsets = (*UserAdmin.fieldsets, ("Verification", {"fields": ("email_verified_at",)}))
    add_fieldsets = ((None, {"classes": ("wide",),
                     "fields": ("username", "email", "password1", "password2")}),)


    def save_model(self, request, obj, form, change):
        if change and "email" in form.changed_data:
            obj.email_verified_at = None
        super().save_model(request, obj, form, change)

class ImageInline(admin.TabularInline):
    model = ListingImage
    extra = 0
    readonly_fields = ["image"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(RoomListing)
class ListingAdmin(AuditAdmin, admin.ModelAdmin):
    list_display = ["title", "owner", "status", "location"]
    list_filter = ["status", "location__city"]
    search_fields = ["title", "owner__username"]
    inlines = [ImageInline]


@admin.register(UserReport)
class ReportAdmin(AuditAdmin, admin.ModelAdmin):
    list_display = ["pk", "subject", "category", "escalated", "status", "created_at"]
    list_filter = ["escalated", "status", "category"]
    ordering = ["-escalated", "-created_at"]
    readonly_fields = ["reporter", "subject", "category", "reason", "listing", "escalated"]


@admin.register(VerificationRequest)
class ReviewAdmin(AuditAdmin, admin.ModelAdmin):
    list_filter = ["status"]
    list_display = ["pk", "status", "created_at"]


@admin.register(ModerationLog)
class LogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "actor", "action", "target_type", "target_id"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register([Location, Amenity, Profile])

