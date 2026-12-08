from axes.models import AccessAttempt
from axes.utils import reset as axes_reset
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import BooleanField, Case, Count, Q, Sum, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from accounts.decorators import access_required

User = get_user_model()
TEMPLATE_DIR = 'admin_staff_portal/core/access_attempts'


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


@access_required('access_attempts_module')
@require_GET
def access_attempts_view(request):
    # Full IP visibility remains restricted to Admin-role users and superusers.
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


@access_required('access_attempts_module')
@require_POST
def reset_access_attempt_view(request, attempt_id):
    if not request.user.is_admin:
        raise PermissionDenied('Only authorized administrators may clear access attempts.')

    attempt = get_object_or_404(AccessAttempt, pk=attempt_id)
    username = (attempt.username or '').strip()
    ip_address = attempt.ip_address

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

    messages.success(request, 'The Axes lockout record was cleared.')
    return redirect('access_attempts:access_attempts')
