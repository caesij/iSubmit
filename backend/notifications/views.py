from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.decorators.http import require_http_methods
from django.core.exceptions import PermissionDenied

from accounts.decorators import access_required
from notifications.forms import SystemNotificationForm
from notifications.helpers import get_role_based_notifications
from notifications.models import Notification, NotificationPreference
from notifications.services import notify_role_subscribers

from notifications.deadline_reminders import (
    get_upcoming_deadline_periods,
    send_period_deadline_reminders,
)

ADMIN_TEMPLATE_DIR = 'admin_staff_portal/notifications'
FACULTY_TEMPLATE_DIR = 'faculty_portal/notifications'
NotificationType = NotificationPreference.NotificationType


def can_send_deadline_reminders(user):
    return (
        user.is_superuser
        or user.has_perms((
            'accounts.access_system_notifications',
            'accounts.send_deadline_reminders',
        ))
    )


@access_required('access_system_notifications', 'create_system_notifications',)
@require_http_methods(['GET', 'POST'])
def create_system_notification_view(request, *, in_dialog=False):
    if request.method == 'POST':
        form = SystemNotificationForm(request.POST)

        if form.is_valid():
            recipient_count = notify_role_subscribers(
                notification_type=NotificationType.SYSTEM_ANNOUNCEMENT,
                title=form.cleaned_data['title'],
                message=form.cleaned_data['message'],
            )

            messages.success(
                request,
                f'Created system notifications for {recipient_count} '
                f'account{"s" if recipient_count != 1 else ""}.',
            )

            if in_dialog:
                return redirect(request.get_full_path())
            return redirect('notifications:notification_list')

        if in_dialog:
            return render_notification_list(request, announcement_form=form)

    else:
        form = SystemNotificationForm()

    context = {'form': form}
    
    return render(request, f'{ADMIN_TEMPLATE_DIR}/create_notification.html', context)


@login_required
@require_http_methods(['POST'])
def send_deadline_reminders_view(request, period_id):
    if not can_send_deadline_reminders(request.user):
        raise PermissionDenied

    result = send_period_deadline_reminders(
        period_id,
        sent_by=request.user,
        allow_repeat=True,
    )

    if result['status'] == 'sent':
        days = result['days_remaining']
        day_word = 'day' if days == 1 else 'days'

        deadline_message = (
            'The deadline is today.' if days == 0
            else f'{days} {day_word} remain before the deadline.'
        )

        messages.success(
            request,
            f"Sent deadline reminders to {result['notified_count']} faculty member(s). "
            f'{deadline_message}',
        )

    elif result['status'] == 'no_recipients':
        messages.info(
            request,
            'No reminders were sent. There are no eligible active faculty members '
            'to notify, or their reminder settings are disabled.',
        )

    elif result['status'] == 'no_active_requirements':
        messages.warning(
            request,
            'No active required requirements are available for this submission period.',
        )

    elif result['status'] == 'no_outstanding_requirements':
        messages.info(
            request,
            'All required documents for this submission period have been submitted. '
            'No deadline reminders were sent.',
        )

    elif result['status'] == 'expired':
        messages.warning(
            request,
            'The submission deadline has already passed.',
        )

    else:
        messages.warning(
            request,
            'This submission period is no longer available for reminders.',
        )

    return redirect('notifications:notification_list')


@login_required
@require_http_methods(['GET'])
def notification_list_data_view(request):
    context = get_role_based_notifications(request)

    page_obj = Paginator(context.pop('notifications'), 7).get_page(
        request.GET.get('page')
    )
    context.update({
        'notifications': page_obj,
        'page_obj': page_obj,
    })

    template_dir = (
        FACULTY_TEMPLATE_DIR if request.user.is_faculty else ADMIN_TEMPLATE_DIR
    )
    html = render_to_string(
        f'{template_dir}/_notifications_list.html',
        context,
        request=request,
    )

    unread_count = Notification.objects.filter(
        user=request.user,
        is_read=False,
    ).count()

    return JsonResponse({
        'html': html,
        'unread_count': unread_count,
    })


@login_required
@require_http_methods(['GET', 'POST'])
def notification_list_view(request):
    if request.method == 'POST':
        if not (request.user.is_admin and request.user.is_superuser):
            raise PermissionDenied
        return create_system_notification_view(request, in_dialog=True)
    return render_notification_list(request)


def render_notification_list(request, announcement_form=None):
    context = get_role_based_notifications(request)
    if request.user.is_admin and request.user.is_superuser:
        context['announcement_form'] = (
            announcement_form if announcement_form is not None else SystemNotificationForm()
        )

    can_send_reminders = can_send_deadline_reminders(request.user)

    context['can_send_deadline_reminders'] = can_send_reminders

    if can_send_reminders:
        context['upcoming_deadline_periods'] = get_upcoming_deadline_periods()

    page_obj = Paginator(context.pop('notifications'), 7).get_page(request.GET.get('page'))

    context.update({
        'notifications': page_obj,
        'page_obj': page_obj,
    })

    template_dir = (
        FACULTY_TEMPLATE_DIR
        if request.user.is_faculty
        else ADMIN_TEMPLATE_DIR
    )

    return render(request, f'{template_dir}/notifications_list.html', context)

@login_required
@require_http_methods(['GET'])
def notification_dropdown_view(request):
    notifications = Notification.objects.filter(
        user=request.user,
    ).order_by('-created_at')[:3]

    unread_count = Notification.objects.filter(
        user=request.user,
        is_read=False,
    ).count()

    context = {
        'notifications': notifications,
        'unread_count': unread_count,
    }
    template_dir = (
        FACULTY_TEMPLATE_DIR if request.user.is_faculty else ADMIN_TEMPLATE_DIR
    )
    html = render_to_string(
        f'{template_dir}/notif_dropdown.html',
        context,
        request=request,
    )

    return JsonResponse({
        'html': html,
        'unread_count': unread_count,
    })


@login_required
@require_http_methods(['POST'])
def mark_notification_read_view(request, notification_id):
    notification = get_object_or_404(
        Notification,
        id=notification_id,
        user=request.user,
    )
    notification.is_read = True
    notification.save(update_fields=['is_read'])

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        unread_count = Notification.objects.filter(
            user=request.user,
            is_read=False,
        ).count()
        return JsonResponse({
            'success': True,
            'notification_id': notification.id,
            'is_read': notification.is_read,
            'unread_count': unread_count,
        })

    if request.POST.get('return_to_list') == '1':
        return redirect('notifications:notification_list')

    if notification.link:
        return redirect(notification.link)

    return redirect('notifications:notification_list')


@login_required
@require_http_methods(['POST'])
def mark_all_notifications_read_view(request):
    Notification.objects.filter(
        user=request.user,
        is_read=False,
    ).update(is_read=True)

    return redirect('notifications:notification_list')
