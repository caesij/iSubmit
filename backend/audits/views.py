from datetime import datetime, time, timedelta

from axes.models import AccessAttempt
from axes.utils import reset as axes_reset
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db.models import BooleanField, Case, Count, Q, Sum, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET, require_POST

from accounts.decorators import access_required
from audits.models import AuditEvent
from audits.services import record_audit_event

User = get_user_model()
TEMPLATE_DIR = 'admin_staff_portal/core/audits'
PAGE_SIZE = 25


def _page_filters(request):
    params = request.GET.copy()
    params.pop('page', None)
    return params.urlencode()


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

    page_obj = Paginator(events, PAGE_SIZE).get_page(request.GET.get('page'))
    statistics = {
        'matching_records': page_obj.paginator.count,
        'events_today': events_today,
        'events_this_week': events_this_week,
    }

    return render(request, f'{TEMPLATE_DIR}/audit_trail.html', {
        'page_title': 'Audit Trail',
        'page_obj': page_obj,
        'events': page_obj.object_list,
        'pagination_query': _page_filters(request),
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
    page_obj = Paginator(attempts, PAGE_SIZE).get_page(request.GET.get('page'))

    return render(request, f'{TEMPLATE_DIR}/access_attempts.html', {
        'page_title': 'Access Attempts',
        'page_obj': page_obj,
        'attempts': page_obj.object_list,
        'pagination_query': _page_filters(request),
        'statistics': statistics,
        'search_query': query,
        'selected_state': state,
        'failure_limit': settings.AXES_FAILURE_LIMIT,
        'cooloff_time': settings.AXES_COOLOFF_TIME,
    })


@access_required('access_audit_trail')
@require_POST
def reset_access_attempt_view(request, attempt_id):
    attempt = get_object_or_404(AccessAttempt, pk=attempt_id)
    username = (attempt.username or '').strip()
    ip_address = attempt.ip_address
    attempt_id_value = str(attempt.pk)

    # Axes' public reset helper clears the actual lockout records used by its backend.
    reset_filters = {}
    if username:
        reset_filters['username'] = username
    if ip_address:
        reset_filters['ip'] = ip_address

    if reset_filters:
        axes_reset(**reset_filters)
    else:
        attempt.delete()

    # The project also keeps an account-level lock flag for its login form.
    if username:
        User.objects.filter(email__iexact=username, is_locked_out=True).update(
            is_locked_out=False,
            locked_out_until=None,
        )

    record_audit_event(
        action=AuditEvent.Action.ACCESS_ATTEMPT_RESET,
        description=f'Cleared failed sign-in attempts for {username or ip_address or "an unknown client"}.',
        request=request,
        target_type='axes.accessattempt',
        target_id=attempt_id_value,
        target_label=f'{username or "Unknown account"} · {ip_address or "No IP recorded"}',
        metadata={'attempt_username': username, 'attempt_ip_address': ip_address or ''},
    )

    messages.success(request, 'The selected Axes access-attempt record and matching account lockout were cleared.')
    return redirect('audits:access_attempts')
