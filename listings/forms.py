from django import forms
from core.security import clean_photo
from .models import RoomListing


class MultipleInput(forms.FileInput):
    allow_multiple_selected = True


class PhotosField(forms.FileField):
    def clean(self, data, initial=None):
        if not data:
            return []
        if len(data) > 8:
            raise forms.ValidationError("Choose up to eight photographs.")
        return [clean_photo(upload) for upload in data]


class ListingForm(forms.ModelForm):
    photos = PhotosField(required=False, widget=MultipleInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))

    class Meta:
        model = RoomListing
        fields = ["title", "description", "location", "rent", "deposit", "room_type", "furnishing",
                  "amenities", "occupancy", "available_from", "house_rules"]
        labels = {"rent": "Monthly rent (₹)", "deposit": "Security deposit (₹)"}
        widgets = {"available_from": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
                   "amenities": forms.CheckboxSelectMultiple}
