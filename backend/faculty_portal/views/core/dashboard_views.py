from django.shortcuts import render
from django.views.decorators.http import require_http_methods
from django.http import JsonResponse

from accounts.decorators import access_required
from faculty_portal.services.faculty_dashboard import get_dashboard_data
from programs.forms import current_academic_year
from submissions.helpers import get_current_active_period

from faculty_portal.helpers.faculty_dashboard import (
    get_overview_queryset,
    serialize_overview_submissions
)


@access_required('access_faculty_dashboard')
@require_http_methods(['GET'])
def dashboard_data_view(request):
    tab = request.GET.get('tab', 'all')

    if request.GET.get('overview_only') == '1':
        return JsonResponse({
            'overview_submissions': serialize_overview_submissions(
                get_overview_queryset(request.user, tab),
                request.user,
            )
        })

    data = get_dashboard_data(request.user)
    data['overview_submissions'] = serialize_overview_submissions(
        get_overview_queryset(request.user, tab),
        request.user,
    )

    return JsonResponse(data)


@access_required('access_faculty_dashboard')
@require_http_methods(['GET'])
def dashboard_view(request):
    tab = request.GET.get('tab', 'all')
    data = get_dashboard_data(request.user)
    current_period = get_current_active_period()
    profile = getattr(request.user, 'faculty_profile', None)
    faculty_details = []
    if profile is not None:
        if profile.faculty_type:
            faculty_details.append(profile.get_faculty_type_display())
        faculty_details.extend(
            profile.assigned_programs.order_by('program_name').values_list('program_name', flat=True)
        )

    context = {
        **data,
        'faculty_details': faculty_details,
        'current_academic_year': current_period.academic_year if current_period else current_academic_year(),
        'current_period': current_period,
        'overview_submissions': get_overview_queryset(request.user, tab)[:5],
        'selected_tab': tab
    }

    return render(request, 'faculty_portal/core/dashboard.html', context)
