from django.core.management.base import BaseCommand
from core.models import PendingMediaDeletion
from core.signals import delete_media


class Command(BaseCommand):
    help = "Retry pending photo deletions after storage outages."

    def handle(self, **options):
        for job in PendingMediaDeletion.objects.order_by("pk")[:100]:
            delete_media(job)
        self.stdout.write(f"Pending media deletions: {PendingMediaDeletion.objects.count()}")
