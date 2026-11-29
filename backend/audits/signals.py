from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver

from audits.models import AuditEvent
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
