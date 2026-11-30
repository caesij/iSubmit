from django.conf import settings
from django.contrib.auth import get_user_model
from django.dispatch import receiver
from django.db.models.signals import post_save
from django.utils import timezone

from axes.signals import user_locked_out

from notifications.models import NotificationPreference
from notifications.services import notify_role_subscribers


User = get_user_model()


@receiver(user_locked_out, dispatch_uid='accounts.handle_user_lockout')
def handle_user_lockout(
    sender,
    request,
    username=None,
    ip_address=None,
    **kwargs,
):
    if not username:
        return

    locked_user = User.objects.filter(
        email__iexact=username,
    ).first()

    if locked_user is None:
        return

    newly_locked = User.objects.filter(
        pk=locked_user.pk,
        is_locked_out=False
    ).update(
        is_locked_out=True,
        locked_out_until=(timezone.now() + settings.AXES_COOLOFF_TIME)
    )

    if not newly_locked:
        return

    if locked_user.is_admin or locked_user.is_superuser:
        return

    notify_role_subscribers(
        notification_type=NotificationPreference.NotificationType.ACCOUNT_LOCKED_OUT,
        title='Account Locked Out',
        message=(
            f'{locked_user.get_full_name() or locked_user.email} '
            'was locked out after repeated failed sign-in attempts.'
        ),
    )


@receiver(post_save, sender=User, dispatch_uid='accounts.ensure_default_security_notification')
def ensure_default_security_notification(sender, instance, created=False, raw=False, **kwargs):
    if not created or raw:
        return

    NotificationPreference.objects.get_or_create(
        user=instance,
        notification_type=NotificationPreference.NotificationType.NEW_LOGIN,
        defaults={
            'enabled': True,
            'email_enabled': True,
            'system_enabled': True,
        },
    )
