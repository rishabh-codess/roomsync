from django import template
from django.urls import reverse

register = template.Library()


@register.filter
def protected_image(field):
    return reverse("protected-image", args=[field.name]) if field else ""
