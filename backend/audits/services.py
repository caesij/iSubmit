from django.core.exceptions import ValidationError
from django.core.validators import validate_ipv46_address
from django.utils.text import Truncator

from audits.models import AuditEvent


def record_audit_event(
    *,
    action,
    description,
    request=None,
    actor=None,
    target=None,
    target_type='',
    target_id='',
    target_label='',
    metadata=None,
):
    if actor is None and request is not None:
        request_user = getattr(request, 'user', None)
        if request_user is not None and request_user.is_authenticated:
            actor = request_user

    actor_name = ''
    if actor is not None:
        actor_name = actor.get_full_name() or getattr(actor, 'email', '') or str(actor)

    if target is not None:
        target_type = target_type or target._meta.label_lower
        target_id = target_id or str(target.pk)
        target_label = target_label or str(target)

    request_meta = getattr(request, 'META', {}) if request is not None else {}
    # Successful login events remain in the audit trail, but their client IP is not stored.
    ip_address = None if action == AuditEvent.Action.AUTH_LOGIN else (request_meta.get('REMOTE_ADDR') or None)
    if ip_address:
        try:
            validate_ipv46_address(ip_address)
        except (ValidationError, TypeError):
            ip_address = None
    user_agent = Truncator(str(request_meta.get('HTTP_USER_AGENT') or '')).chars(512)

    return AuditEvent.objects.create(
        actor=actor,
        actor_name=Truncator(actor_name).chars(255),
        action=action,
        description=description,
        target_type=target_type,
        target_id=str(target_id or ''),
        target_label=Truncator(str(target_label or '')).chars(255),
        ip_address=ip_address,
        user_agent=user_agent,
        metadata=metadata or {},
    )
