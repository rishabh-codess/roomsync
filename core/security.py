import hashlib
from functools import wraps
from io import BytesIO
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from unicodedata import normalize
from django.utils.crypto import salted_hmac
from PIL import Image, ImageOps, UnidentifiedImageError
from .models import RateBucket


def rate_limit(scope, limit=8, *, field=None, daily=False):
    def decorate(view):
        @wraps(view)
        def guarded(request, *args, **kwargs):
            if request.method == "POST":
                identity = request.user.pk if request.user.is_authenticated else request.META.get("REMOTE_ADDR", "")
                if field:
                    identity = salted_hmac(scope, normalize("NFKC", request.POST.get(field, "")).strip().casefold()).hexdigest()
                now = timezone.now().replace(minute=0, second=0, microsecond=0)
                if daily:
                    now = now.replace(hour=0)
                key = hashlib.sha256(f"{scope}:{identity}".encode()).hexdigest()
                with transaction.atomic():
                    bucket, _ = RateBucket.objects.select_for_update().get_or_create(key=key, defaults={"window": now})
                    if bucket.window != now:
                        bucket.window, bucket.count = now, 0
                    if bucket.count >= limit:
                        return HttpResponse("Too many attempts. Try again later.", status=429)
                    bucket.count += 1
                    bucket.save()
            return view(request, *args, **kwargs)
        return guarded
    return decorate


def clean_photo(upload):
    if upload.size > 5 * 1024 * 1024:
        raise ValidationError("Images must be 5 MB or smaller.")
    try:
        with Image.open(upload) as image:
            if image.format not in {"JPEG", "PNG", "WEBP"} or image.width * image.height > 16_000_000:
                raise ValidationError("Choose a JPEG, PNG or WebP image under 16 megapixels.")
            cleaned = ImageOps.exif_transpose(image).convert("RGB")
            cleaned.thumbnail((1800, 1800))
            output = BytesIO()
            cleaned.save(output, "JPEG", quality=87)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValidationError("This image could not be read.") from exc
    return ContentFile(output.getvalue(), name=f"{uuid4().hex}.jpg")
