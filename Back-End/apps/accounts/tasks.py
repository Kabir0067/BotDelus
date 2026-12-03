from datetime import timedelta

from celery import shared_task
from django.utils import timezone


@shared_task
def cleanup_otp_codes():
    from .models import AuthEvent, EmailOTP

    now = timezone.now()
    removed, _ = EmailOTP.objects.filter(expires_at__lt=now - timedelta(days=2)).delete()
    AuthEvent.objects.filter(created_at__lt=now - timedelta(days=365)).delete()
    return removed
