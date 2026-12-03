from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.urls import reverse
from django.utils import timezone

from notifications.models import DeadlineReminder, NotificationPreference
from notifications.services import notify_users
from role_management.models import Role
from submissions.models import (
    DocumentSubmission,
    StatusModel,
    SubmissionPeriod,
    UploadSlot,
)

User = get_user_model()
NotificationType = NotificationPreference.NotificationType


def _outstanding_required_slots(period=None):
    # Return active required slots that are missing or need revision.

    """
    This intentionally mirrors the compliance calculation: a slot is complete
    once it has a submission whose status is not NEEDS_REVISION.
    """
    slots = (
        UploadSlot.objects.active()
        .required()
        .filter(
            Q(submission__isnull=True)
            | Q(submission__status=DocumentSubmission.SubmissionStatus.NEEDS_REVISION)
        )
    )

    if period is not None:
        slots = slots.filter(requirement__period=period)

    return slots


def get_upcoming_deadline_periods():
    outstanding_slots = _outstanding_required_slots().filter(
        requirement__period_id=OuterRef('pk'),
    )

    return (
        SubmissionPeriod.objects
        .filter(
            status=StatusModel.ReqStatus.ACTIVE,
            deadline__gt=timezone.now(),
        )
        .annotate(
            has_outstanding_requirements=Exists(outstanding_slots)
        )
        .filter(has_outstanding_requirements=True)
        .order_by('deadline')
    )


def _days_until_deadline(deadline, current_timezone=None):
    current_timezone = current_timezone or timezone.get_current_timezone()

    today = timezone.localdate(timezone=current_timezone)
    deadline_date = timezone.localtime(
        deadline,
        current_timezone,
    ).date()

    return (deadline_date - today).days


def send_period_deadline_reminders(
    period_id,
    sent_by=None,
    *,
    two_days_before=False,
    allow_repeat=False,
):
    with transaction.atomic():
        period = (
            SubmissionPeriod.objects
            .select_for_update()
            .filter(
                pk=period_id,
                status=StatusModel.ReqStatus.ACTIVE,
            )
            .first()
        )

        if not period:
            return {
                'status': 'unavailable',
                'notified_count': 0,
            }

        if period.deadline <= timezone.now():
            return {
                'status': 'expired',
                'notified_count': 0,
            }

        active_required_slots = (
            UploadSlot.objects.active()
            .required()
            .filter(requirement__period=period)
        )

        if not active_required_slots.exists():
            return {
                'status': 'no_active_requirements',
                'notified_count': 0,
            }

        recipient_slots = _outstanding_required_slots(period)
        if not recipient_slots.exists():
            return {
                'status': 'no_outstanding_requirements',
                'notified_count': 0,
            }

        reminder_timezone = timezone.get_current_timezone()

        days_remaining = _days_until_deadline(
            period.deadline,
            reminder_timezone,
        )

        if two_days_before and days_remaining != 2:
            return {
                'status': 'not_due',
                'days_remaining': days_remaining,
                'notified_count': 0,
            }

        # Keep duplicate protection for automatic reminders.
        # Manual reminders can always be sent again.
        if not allow_repeat:
            already_reminded = DeadlineReminder.objects.filter(
                period=period,
                deadline_snapshot=period.deadline,
            ).values('faculty_id')

            recipient_slots = recipient_slots.exclude(
                faculty_id__in=already_reminded
            )

        faculty_ids = (
            recipient_slots
            .values_list('faculty_id', flat=True)
            .distinct()
        )

        recipients = User.objects.filter(
            pk__in=faculty_ids,
            role__code=Role.Code.FACULTY,
            is_active=True,
        )

        days_label = (
            'today' if days_remaining == 0
            else f'in {days_remaining} days'
        )

        deadline_text = timezone.localtime(
            period.deadline,
            reminder_timezone,
        ).strftime('%B %d, %Y at %I:%M %p')

        title = 'Submission Deadline Approaching'

        period_label = (f'{period.academic_year_display} ({period.get_semester_display()})')
        message = (
            f'The submission period for {period_label} is approaching its deadline, '
            f'which is {days_label}. The deadline is {deadline_text}. Please review '
            'your assigned requirements and submit any outstanding documents before '
            'the deadline. Documents returned for revision must also be corrected '
            'and resubmitted by this date.'
        )

        notified_user_ids = notify_users(
            recipients,
            NotificationType.DEADLINE_REMINDER,
            title,
            message,
            link=reverse('faculty_portal:upload_files'),
            email_subject=title,
            email_message=lambda faculty: (
                f'Dear {faculty.get_full_name() or faculty.email},\n\n'
                f'This is a reminder that the submission deadline for '
                f'{period_label} is {days_label}.\n\n'
                f'Submission period: {period_label}\n'
                f'Deadline: {deadline_text}\n\n'
                'Our records indicate that one or more required submissions assigned '
                'to your account remain outstanding or require revision. Please sign '
                'in to iSubmit, review the requirements listed in your Submission Bin, '
                'and upload any missing or corrected documents before the deadline. '
                'Documents submitted after the stated deadline may be recorded as late, '
                'in accordance with the applicable submission procedures.\n\n'
                'For assistance, please contact the appropriate institutional office.\n\n'
                'Best Regards,\n'
                'iSubmit Administration'
            ),
            return_user_ids=True,
        )

        if notified_user_ids:
            DeadlineReminder.objects.bulk_create(
                [
                    DeadlineReminder(
                        period=period,
                        faculty_id=user_id,
                        deadline_snapshot=period.deadline,
                        sent_by=sent_by,
                    )
                    for user_id in notified_user_ids
                ],
                ignore_conflicts=True,
            )

        return {
            'status': 'sent' if notified_user_ids else 'no_recipients',
            'days_remaining': days_remaining,
            'notified_count': len(notified_user_ids),
        }


def send_two_day_deadline_reminders():
    system_timezone = timezone.get_default_timezone()

    target_date = (
        timezone.localdate(timezone=system_timezone)
        + timedelta(days=2)
    )

    start = timezone.make_aware(
        datetime.combine(target_date, time.min),
        system_timezone,
    )

    end = start + timedelta(days=1)

    period_ids = (
        SubmissionPeriod.objects
        .filter(
            status=StatusModel.ReqStatus.ACTIVE,
            deadline__gte=start,
            deadline__lt=end,
        )
        .values_list('pk', flat=True)
    )

    total_notified = 0

    for period_id in period_ids.iterator():
        result = send_period_deadline_reminders(
            period_id,
            two_days_before=True,
        )

        total_notified += result['notified_count']

    return total_notified
