from django.conf import settings
from django.contrib.auth.signals import user_login_failed, user_logged_in, user_logged_out
from django.core.exceptions import ValidationError
from django.core.validators import validate_ipv46_address
from django.dispatch import receiver
from django.utils.text import Truncator
from audits.models import AuditEvent, FailedLoginAttempt
from audits.services import record_audit_event


@receiver(user_logged_in, dispatch_uid='audits.record_successful_login')
def record_successful_login(sender, request, user, **kwargs):
    record_audit_event(
        action=AuditEvent.Action.AUTH_LOGIN,
        description=f'{user.get_full_name() or user.email} signed in.',
        request=request,
        actor=user,
        target=user,
    )


@receiver(user_logged_out, dispatch_uid='audits.record_successful_logout')
def record_successful_logout(sender, request, user, **kwargs):
    if user is None:
        return

    record_audit_event(
        action=AuditEvent.Action.AUTH_LOGOUT,
        description=f'{user.get_full_name() or user.email} signed out.',
        request=request,
        actor=user,
        target=user,
    )


@receiver(user_login_failed, dispatch_uid='audits.record_failed_login_attempt')
def record_failed_login_attempt(sender, credentials, request=None, **kwargs):
    """Persist a bounded security history without changing Axes' lockout counters."""
    credentials = credentials or {}
    username_field = getattr(settings, 'AXES_USERNAME_FORM_FIELD', 'username')
    username = credentials.get(username_field) or credentials.get('email') or ''

    request_meta = getattr(request, 'META', {}) if request is not None else {}
    ip_address = (
        getattr(request, 'axes_ip_address', None)
        or request_meta.get('REMOTE_ADDR')
        or None
    )
    if ip_address:
        try:
            validate_ipv46_address(ip_address)
        except (ValidationError, TypeError):
            ip_address = None

    FailedLoginAttempt.objects.create(
        username=Truncator(str(username)).chars(255),
        ip_address=ip_address,
        user_agent=Truncator(str(request_meta.get('HTTP_USER_AGENT') or '')).chars(512),
        path_info=Truncator(str(getattr(request, 'path', '') or '')).chars(512),
    )
