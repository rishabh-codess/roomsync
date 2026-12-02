import logging
from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver
from listings.models import ListingImage
from profiles.models import Profile

logger = logging.getLogger(__name__)


def remove_media(field):
    storage, name = field.storage, field.name

    def remove():
        try:
            storage.delete(name)
        except Exception:
            logger.exception("media_delete_failed")

    if name:
        transaction.on_commit(remove)


@receiver(post_delete, sender=Profile)
def remove_profile_image(sender, instance, **kwargs):
    remove_media(instance.photo)


@receiver(post_delete, sender=ListingImage)
def remove_listing_image(sender, instance, **kwargs):
    remove_media(instance.image)


@receiver(pre_save, sender=Profile)
def find_previous_photo(sender, instance, **kwargs):
    previous = sender.objects.filter(pk=instance.pk).only("photo").first() if instance.pk else None
    instance.previous_photo = previous.photo if previous and previous.photo != instance.photo else None


@receiver(post_save, sender=Profile)
def remove_previous_photo(sender, instance, **kwargs):
    if instance.previous_photo:
        remove_media(instance.previous_photo)
