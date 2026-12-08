from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from axes.models import AccessAttempt, AccessLog


@shared_task(name='access_attempts.purge_expired_security_ip_data')
def purge_expired_security_ip_data():
    retention_days = max(1, int(settings.SECURITY_IP_RETENTION_DAYS))
    cutoff = timezone.now() - timedelta(days=retention_days)

    with transaction.atomic():
        deleted_axes_attempts, _ = AccessAttempt.objects.filter(
            attempt_time__lt=cutoff,
        ).delete()
        deleted_access_logs, _ = AccessLog.objects.filter(
            attempt_time__lt=cutoff,
        ).delete()

    return {
        'deleted_axes_attempts': deleted_axes_attempts,
        'deleted_axes_access_logs': deleted_access_logs,
    }
