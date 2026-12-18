import logging
from django.db import transaction
from django.core.files.storage import default_storage
from .models import PendingMediaDeletion
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver
from listings.models import ListingImage
from profiles.models import Profile

logger = logging.getLogger(__name__)


def remove_media(field):
    storage, name = field.storage, field.name

    if name:
        job, _ = PendingMediaDeletion.objects.get_or_create(name=name)
        transaction.on_commit(lambda: delete_media(job, storage), robust=True)


def delete_media(job, storage=default_storage):
    if (Profile.objects.filter(photo=job.name).exists()
            or ListingImage.objects.filter(image=job.name).exists()):
        job.delete()
        return
    try:
        storage.delete(job.name)
    except Exception:
        logger.error("media_delete_pending job=%s", job.pk)
    else:
        job.delete()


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
