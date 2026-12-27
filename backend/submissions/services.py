import logging

from django.db import transaction
from django.urls import reverse
from core.date_formatting import format_display_date

from admin_staff_portal.realtime import (
    refresh_management_dashboard,
    refresh_reviewer_dashboard,
    refresh_submission_pages,
)
from faculty_portal.realtime import (
    refresh_all_faculty_submission_bins,
    refresh_faculty_dashboard,
)
from notifications.models import NotificationPreference
from notifications.services import notify_users
from submissions.helpers import get_target_faculty_queryset
from submissions.models import Requirement, active_q

logger = logging.getLogger(__name__)
NotificationType = NotificationPreference.NotificationType

NOTICES = {
    'created': (
        NotificationType.REQUIREMENTS_OPENED,
        'New Submission Requirements',
        (
            'The submission requirements for {period} are now available in iSubmit. '
            'Please review the requirements assigned to your account and prepare '
            'the necessary documents. The submission deadline is {deadline}. '
            'Ensure that all required documents are uploaded through the Submission '
            'Bin on or before the stated deadline.'
        ),
        (
            'The submission requirements for {period} have been published and are '
            'now available in your iSubmit account. Please review each assigned '
            'requirement, prepare the corresponding documents, and submit them '
            'through the Submission Bin before the stated deadline.'
        ),
    ),
    'deadline_changed': (
        NotificationType.DEADLINE_CHANGED,
        'Submission Deadline Updated',
        (
            'The submission deadline for {period} has been updated. The revised '
            'deadline is {deadline}. Please use this updated date when planning '
            'your submissions and ensure that all outstanding required documents '
            'are submitted before the revised deadline.'
        ),
        (
            'The submission deadline for {period} has been changed. The revised '
            'deadline is provided below. Please update your submission schedule '
            'accordingly and ensure that all outstanding required documents are '
            'submitted before the revised deadline.'
        ),
    ),
}


def save_requirements(period, rows):
    existing = {requirement.pk: requirement for requirement in period.requirements.all()}

    for position, row in enumerate(rows):
        if not row:
            continue

        requirement_id = row.get('id')
        requirement = existing.get(requirement_id)
        
        if requirement is None:
            requirement = Requirement(period=period)

        old_template_name = requirement.template_file.name if requirement.template_file else ''
        
        for field in Requirement.SETTING_FIELDS:
            setattr(requirement, field, row[field])

        requirement.order = position
        requirement.status = (
            Requirement.ReqStatus.ACTIVE
            if row['include']
            else Requirement.ReqStatus.INACTIVE
        )

        uploaded_template = row.get('template_file')
        
        if uploaded_template:
            requirement.template_file = uploaded_template

        requirement.save()

        new_template_name = requirement.template_file.name if requirement.template_file else ''
        
        if old_template_name and old_template_name != new_template_name:
            storage = requirement.template_file.storage
            transaction.on_commit(
                lambda storage=storage, name=old_template_name: storage.delete(name)
            )


def publish_updates(period=None, notice=None):
    try:
        refresh_management_dashboard()
        refresh_reviewer_dashboard()
        refresh_submission_pages()
        refresh_all_faculty_submission_bins()
    except Exception:
        logger.exception('Could not refresh dashboards after requirement updates.')

    faculty_queryset = get_target_faculty_queryset()

    if period is not None and notice in NOTICES:
        faculty_queryset = faculty_queryset.filter(
            upload_slots__requirement__period=period,
        ).filter(
            active_q('upload_slots__requirement__')
        ).distinct()

    faculty_members = list(faculty_queryset)

    for faculty in faculty_members:
        try:
            refresh_faculty_dashboard(faculty)
        except Exception:
            logger.exception(
                'Could not refresh the faculty dashboard for user %s.',
                faculty.pk,
            )

    notice_details = NOTICES.get(notice)
    if not notice_details or not faculty_members:
        return

    notification_type, title, message_template, email_template = notice_details

    def format_notice(template, faculty):
        return template.format(
            period=period,
            deadline=format_display_date(period.deadline, faculty),
        )

    try:
        notify_users(
            faculty_members,
            notification_type=notification_type,
            title=title,
            message=lambda faculty: format_notice(message_template, faculty),
            link=reverse('faculty_portal:upload_files'),
            email_subject=title,
            email_message=lambda faculty: (
                f'Dear {faculty.get_full_name() or faculty.email},\n\n'
                f'{format_notice(email_template, faculty)}\n\n'
                f'Submission period: {period}\n'
                f'Submission deadline: {format_display_date(period.deadline, faculty)}\n\n'
                'Please sign in to your iSubmit account and open the Submission Bin '
                'to review your assigned requirements and submission status. If you '
                'require clarification about the requirements or deadline, please '
                'contact the appropriate institutional office.\n\n'
                'Best Regards,\n'
                'iSubmit Administration'
            ),
        )
    except Exception:
        logger.exception('Could not send requirement notifications.')
