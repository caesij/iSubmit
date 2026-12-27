from datetime import datetime, time, timedelta
import csv
from django.http import HttpResponse

from axes.models import AccessAttempt
from axes.utils import reset as axes_reset
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import BooleanField, Case, Count, Q, Sum, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET, require_POST

from accounts.decorators import access_required
from audits.models import AuditEvent
from audits.privacy import mask_ip_address
from audits.services import record_audit_event

User = get_user_model()
TEMPLATE_DIR = 'admin_staff_portal/core/audits'


def _local_datetime(value, *, end=False):
    parsed_date = parse_date(value or '')
    if parsed_date is None:
        return None

    boundary = time.max if end else time.min
    return timezone.make_aware(
        datetime.combine(parsed_date, boundary),
        timezone.get_current_timezone(),
    )


@access_required('access_audit_trail')
@require_GET
def audit_trail_view(request):
    now = timezone.now()
    today_start = timezone.make_aware(
        datetime.combine(timezone.localdate(), time.min),
        timezone.get_current_timezone(),
    )
    seven_days_ago = now - timedelta(days=7)

    events_today = AuditEvent.objects.filter(created_at__gte=today_start).count()
    events_this_week = AuditEvent.objects.filter(created_at__gte=seven_days_ago).count()

    query = request.GET.get('q', '').strip()
    action = request.GET.get('action', '').strip()
    date_from = request.GET.get('from', '').strip()
    date_to = request.GET.get('to', '').strip()

    events = AuditEvent.objects.select_related('actor')

    if query:
        events = events.filter(
            Q(actor_name__icontains=query)
            | Q(description__icontains=query)
            | Q(target_label__icontains=query)
            | Q(target_type__icontains=query)
            | Q(ip_address__icontains=query)
        )

    valid_actions = {value for value, _label in AuditEvent.Action.choices}
    if action in valid_actions:
        events = events.filter(action=action)
    else:
        action = ''

    start = _local_datetime(date_from)
    end = _local_datetime(date_to, end=True)
    if start and end and start > end:
        start = end = None
        date_from = date_to = ''
    if start:
        events = events.filter(created_at__gte=start)
    if end:
        events = events.filter(created_at__lte=end)

    events = events.order_by('-created_at', '-pk')
    paginator = Paginator(events, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    for event in page_obj.object_list:
        event.masked_ip_address = mask_ip_address(event.ip_address)
        event.display_target_label = event.target_label or '—'
        event.display_description = event.description
        if event.action == AuditEvent.Action.ACCESS_ATTEMPT_RESET:
            metadata = event.metadata or {}
            username = metadata.get('attempt_username') or ''
            if ' · ' in event.display_target_label:
                event.display_target_label = username or event.display_target_label.split(' · ', 1)[0]
            if not username and ' for ' in event.display_description:
                event.display_description = 'Cleared failed sign-in attempts for an unknown account.'
    matching_records = paginator.count
    pagination_query = request.GET.copy()
    pagination_query.pop('page', None)
    statistics = {
        'matching_records': matching_records,
        'events_today': events_today,
        'events_this_week': events_this_week,
    }

    return render(request, f'{TEMPLATE_DIR}/audit_trail.html', {
        'page_title': 'Audit Trail',
        'events': page_obj.object_list,
        'page_obj': page_obj,
        'pagination_query': pagination_query.urlencode(),
        'matching_records': matching_records,
        'statistics': statistics,
        'search_query': query,
        'selected_action': action,
        'date_from': date_from,
        'date_to': date_to,
        'action_choices': AuditEvent.Action.choices,
    })


def _get_access_attempt_queryset():
    failure_limit = int(settings.AXES_FAILURE_LIMIT)
    lockout_condition = Q(failures_since_start__gte=failure_limit)

    cooloff = settings.AXES_COOLOFF_TIME
    if cooloff is not None:
        lockout_condition &= Q(attempt_time__gte=timezone.now() - cooloff)

    return AccessAttempt.objects.annotate(
        is_locked=Case(
            When(lockout_condition, then=Value(True)),
            default=Value(False),
            output_field=BooleanField(),
        )
    )


@access_required('access_audit_trail')
@require_GET
def access_attempts_view(request):
    # The full-IP view is intentionally restricted to Admin-role users and superusers.
    if not request.user.is_admin:
        raise PermissionDenied('Only authorized administrators may view full IP addresses.')

    all_attempts = _get_access_attempt_queryset()
    statistics = all_attempts.aggregate(
        total_records=Count('pk'),
        locked_records=Count('pk', filter=Q(is_locked=True)),
        total_failures=Sum('failures_since_start'),
    )

    query = request.GET.get('q', '').strip()
    state = request.GET.get('state', '').strip().lower()
    attempts = all_attempts

    if query:
        attempts = attempts.filter(
            Q(username__icontains=query)
            | Q(ip_address__icontains=query)
            | Q(user_agent__icontains=query)
            | Q(path_info__icontains=query)
        )

    if state == 'locked':
        attempts = attempts.filter(is_locked=True)
    elif state == 'unlocked':
        attempts = attempts.filter(is_locked=False)
    else:
        state = ''

    attempts = attempts.order_by('-attempt_time', '-pk')
    paginator = Paginator(attempts, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    matching_records = paginator.count
    pagination_query = request.GET.copy()
    pagination_query.pop('page', None)

    return render(request, f'{TEMPLATE_DIR}/access_attempts.html', {
        'page_title': 'Access Attempts',
        'attempts': page_obj.object_list,
        'page_obj': page_obj,
        'pagination_query': pagination_query.urlencode(),
        'matching_records': matching_records,
        'statistics': statistics,
        'search_query': query,
        'selected_state': state,
        'failure_limit': settings.AXES_FAILURE_LIMIT,
        'cooloff_time': settings.AXES_COOLOFF_TIME,
    })


@access_required('access_audit_trail')
@require_POST
def reset_access_attempt_view(request, attempt_id):
    if not request.user.is_admin:
        raise PermissionDenied('Only authorized administrators may clear access attempts.')

    attempt = get_object_or_404(AccessAttempt, pk=attempt_id)
    username = (attempt.username or '').strip()
    ip_address = attempt.ip_address
    attempt_id_value = str(attempt.pk)

    # Axes' public reset helper clears the actual lockout records
    reset_filters = {}
    if username:
        reset_filters['username'] = username
    if ip_address:
        reset_filters['ip'] = ip_address

    if reset_filters:
        axes_reset(**reset_filters)
    else:
        attempt.delete()

    if username:
        User.objects.filter(email__iexact=username, is_locked_out=True).update(
            is_locked_out=False,
            locked_out_until=None,
        )

    record_audit_event(
        action=AuditEvent.Action.ACCESS_ATTEMPT_RESET,
        description=f'Cleared failed sign-in attempts for {username or "an unknown account"}.',
        request=request,
        target_type='axes.accessattempt',
        target_id=attempt_id_value,
        target_label=username or 'Unknown account',
        metadata={'attempt_username': username},
    )

    messages.success(request, 'The Axes lockout record was cleared.')
    return redirect('audits:access_attempts')


@access_required('access_audit_trail')
@require_POST
def delete_oldest_audit_events_view(request):
    if not request.user.is_admin:
        raise PermissionDenied('Only authorized administrators may delete audit records.')

    with transaction.atomic():
        oldest_ids = list(
            AuditEvent.objects.order_by('created_at', 'pk')
            .values_list('pk', flat=True)[:30]
        )
        deleted_count = AuditEvent.objects.filter(pk__in=oldest_ids).delete()[0] if oldest_ids else 0

        if deleted_count:
            record_audit_event(
                action=AuditEvent.Action.AUDIT_PURGE,
                description=f'Deleted the oldest {deleted_count} audit trail record(s).',
                request=request,
                target_type='audits.AuditEvent',
                target_label=f'{deleted_count} oldest record(s)',
                metadata={'count': deleted_count},
            )

    if deleted_count:
        messages.success(request, f'{deleted_count} oldest audit trail record(s) were deleted.')
    else:
        messages.info(request, 'There are no audit records to delete.')

    return redirect('audits:audit_trail')


@access_required('access_audit_trail')
@require_GET
def export_audit_trail_view(request):
    query=request.GET.get('q','').strip(); action=request.GET.get('action','').strip()
    date_from=request.GET.get('from','').strip(); date_to=request.GET.get('to','').strip()
    
    events=AuditEvent.objects.select_related('actor')
    
    if query: events=events.filter(Q(actor_name__icontains=query)|Q(description__icontains=query)|Q(target_label__icontains=query)|Q(target_type__icontains=query)|Q(ip_address__icontains=query))
    
    if action in {value for value,_ in AuditEvent.Action.choices}: events=events.filter(action=action)
    
    start=_local_datetime(date_from); end=_local_datetime(date_to,end=True)
    
    if start and end and start>end: start=end=None
    
    if start: events=events.filter(created_at__gte=start)
    
    if end: events=events.filter(created_at__lte=end)
    
    response=HttpResponse(content_type='text/csv; charset=utf-8')
    response.write('\ufeff')
    response['Content-Disposition']='attachment; filename="isubmit-audit-trail.csv"'
    response['Cache-Control']='no-store'
    
    writer=csv.writer(response); writer.writerow(['Timestamp (Asia/Manila)','Actor','Action','Description','Target Type','Target','IP Address'])
    
    for event in events.order_by('-created_at','-pk').iterator():
        values=[timezone.localtime(event.created_at).isoformat(),event.actor_name,event.get_action_display(),event.description,event.target_type,event.target_label,mask_ip_address(event.ip_address)]
        writer.writerow([("'"+value if isinstance(value,str) and value.startswith(('=','+','-','@','\t','\r')) else value) for value in values])
    
    record_audit_event(action=AuditEvent.Action.AUDIT_EXPORT,description='Exported filtered audit trail records.',request=request,metadata={'query':query,'action':action,'from':date_from,'to':date_to})
    
    return response
