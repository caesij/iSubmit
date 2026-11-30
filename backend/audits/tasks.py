from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from axes.models import AccessAttempt, AccessLog
from audits.models import AuditEvent, FailedLoginAttempt


@shared_task(name='audits.purge_expired_security_ip_data')
def purge_expired_security_ip_data():
    """Delete expired failed-login history and anonymize old audit IP data."""
    retention_days = max(1, int(settings.SECURITY_IP_RETENTION_DAYS))
    cutoff = timezone.now() - timedelta(days=retention_days)

    with transaction.atomic():
        anonymized_audit_ips = AuditEvent.objects.filter(
            created_at__lt=cutoff,
            ip_address__isnull=False,
        ).update(ip_address=None)

        # Remove IPs copied into older access-attempt reset audit entries by prior code.
        old_reset_events = AuditEvent.objects.filter(
            action=AuditEvent.Action.ACCESS_ATTEMPT_RESET,
            created_at__lt=cutoff,
        ).only('pk', 'metadata', 'target_label', 'description')
        events_to_update = []
        for event in old_reset_events.iterator(chunk_size=500):
            metadata = dict(event.metadata or {})
            changed = False
            if metadata.pop('attempt_ip_address', None) is not None:
                event.metadata = metadata
                changed = True

            username = metadata.get('attempt_username') or ''
            if ' · ' in event.target_label:
                event.target_label = username or event.target_label.split(' · ', 1)[0]
                changed = True
            if not username and ' for ' in event.description:
                event.description = 'Cleared failed sign-in attempts for an unknown account.'
                changed = True

            if changed:
                events_to_update.append(event)

            if len(events_to_update) >= 500:
                AuditEvent.objects.bulk_update(
                    events_to_update,
                    ('metadata', 'target_label', 'description'),
                    batch_size=500,
                )
                events_to_update.clear()

        if events_to_update:
            AuditEvent.objects.bulk_update(
                events_to_update,
                ('metadata', 'target_label', 'description'),
                batch_size=500,
            )

        deleted_history, _ = FailedLoginAttempt.objects.filter(
            created_at__lt=cutoff,
        ).delete()
        deleted_axes, _ = AccessAttempt.objects.filter(
            attempt_time__lt=cutoff,
        ).delete()
        deleted_access_logs, _ = AccessLog.objects.filter(
            attempt_time__lt=cutoff,
        ).delete()

    return {
        'anonymized_audit_ips': anonymized_audit_ips,
        'deleted_failed_login_history': deleted_history,
        'deleted_axes_attempts': deleted_axes,
        'deleted_axes_access_logs': deleted_access_logs,
    }
