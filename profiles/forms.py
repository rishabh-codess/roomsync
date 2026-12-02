from django import forms
from core.security import clean_photo
from .models import HousingPreference, INTENTIONS, LIFESTYLE, LifestylePreference, Profile


class ProfilePhotoInput(forms.ClearableFileInput):
    template_name = "photo_input.html"

class ProfileForm(forms.ModelForm):
    photo = forms.FileField(required=False, widget=ProfilePhotoInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))

    class Meta:
        model = Profile
        fields = ["name", "age", "occupation", "current_city", "photo", "avatar_style", "introduction"]
        labels = {"avatar_style": "Default avatar"}
        help_texts = {"avatar_style": "Choose how your profile appears when you haven’t uploaded a photo."}

    def clean_avatar_style(self):
        return self.cleaned_data["avatar_style"] or Profile.Avatar.NEUTRAL

    def clean_photo(self):
        photo = self.cleaned_data["photo"]
        if "photo" in self.files:
            return clean_photo(photo)
        return photo


class HousingForm(forms.ModelForm):
    intentions = forms.MultipleChoiceField(choices=INTENTIONS.items(), widget=forms.CheckboxSelectMultiple)

    class Meta:
        model = HousingPreference
        fields = ["intentions", "location", "budget", "move_in", "room_type", "occupancy", "requirements"]
        labels = {"budget": "Monthly budget (₹)", "location": "Preferred locality"}
        widgets = {"move_in": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}


class LifestyleForm(forms.ModelForm):
    class Meta:
        model = LifestylePreference
        fields = list(LIFESTYLE)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, choices in LIFESTYLE.items():
            self.fields[name] = forms.ChoiceField(required=False, choices=[("", "No preference"), *[(v, v) for v in choices]])

