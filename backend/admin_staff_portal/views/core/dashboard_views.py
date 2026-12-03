from django.shortcuts import redirect, render
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from accounts.models import User
from accounts.decorators import access_required
from admin_staff_portal.services.management_dashboard import get_management_dashboard_data
from admin_staff_portal.services.reviewer_dashboard import get_reviewer_dashboard_data
from core.date_formatting import format_display_date
from programs.forms import current_academic_year
from submissions.helpers import get_current_active_period as _get_current_active_period


def _has_selected_superuser_dashboard(user, dashboard):
    return (
        not user.is_superuser
        or user.preferred_dashboard == dashboard
    )


def _selected_dashboard_redirect(request, dashboard):
    if _has_selected_superuser_dashboard(request.user, dashboard):
        return None

    destination = (
        'admin_staff_portal:reviewer_dashboard'
        if request.user.preferred_dashboard == User.DashboardChoice.REVIEWER
        else 'admin_staff_portal:management_dashboard'
    )
    return redirect(destination)


@access_required('access_admin_dashboard')
@require_http_methods(['GET'])
def management_dashboard_data_view(request):
    if not _has_selected_superuser_dashboard(
        request.user,
        User.DashboardChoice.MANAGEMENT,
    ):
        raise PermissionDenied('This dashboard is not selected for your account.')

    data = get_management_dashboard_data()

    documents_overview = []

    for submission in data['documents_overview']:
        latest_submission_date = submission.submitted_at

        documents_overview.append({
            'faculty_id': submission.faculty.id,
            'faculty': submission.faculty.get_full_name(),
            'faculty_type': submission.faculty.faculty_profile.get_faculty_type_display(),
            'bin_title': submission.requirement.requirement_title,
            'latest_submission_date': format_display_date(
                latest_submission_date,
                request.user,
            ),
            'status': submission.status,
            'is_late': submission.is_late,
            'faculty_bins_url': reverse(
                'admin_staff_portal:faculty_submission_bins_view',
                args=[submission.faculty.id]
            )
        })

    return JsonResponse({
        'faculty_count': data['faculty_count'],
        'approved_count': data['approved_count'],
        'submitted_count': data['submitted_count'],
        'pending_approval_count': data['pending_approval_count'],
        'active_requirement_count': data['active_requirement_count'],

        'fully_compliant_count': data['fully_compliant_count'],
        'in_progress_count': data['in_progress_count'],
        'not_submitted_count': data['not_submitted_count'],

        'fully_compliant_percentage': data['fully_compliant_percentage'],
        'in_progress_percentage': data['in_progress_percentage'],
        'not_submitted_percentage': data['not_submitted_percentage'],

        'submission_trends': data['submission_trends'],
        'documents_overview': documents_overview,
        
        'compliance_by_department': data['compliance_by_department'],
    })


@access_required('access_admin_dashboard')
@require_http_methods(['GET'])
def management_dashboard_view(request):
    response = _selected_dashboard_redirect(
        request,
        User.DashboardChoice.MANAGEMENT,
    )
    if response:
        return response

    context = get_management_dashboard_data()
    context['current_academic_year'] = current_academic_year()
    context['current_period'] = _get_current_active_period()

    return render(request, 'admin_staff_portal/core/management_dashboard.html', context)
    

@access_required('access_staff_dashboard')
@require_http_methods(['GET'])
def reviewer_dashboard_data_view(request):
    if not _has_selected_superuser_dashboard(
        request.user,
        User.DashboardChoice.REVIEWER,
    ):
        raise PermissionDenied('This dashboard is not selected for your account.')

    data = get_reviewer_dashboard_data()

    documents_overview = []
    
    for submission in data['documents_overview']:
        latest_submission_date = submission.submitted_at

        documents_overview.append({
            'faculty_id': submission.faculty.id,
            'faculty': submission.faculty.get_full_name(),
            'faculty_type': submission.faculty.faculty_profile.get_faculty_type_display(),
            'bin_title': submission.requirement.requirement_title,
            'latest_submission_date': format_display_date(
                latest_submission_date,
                request.user,
            ),
            'status': submission.status,
            'is_late': submission.is_late,
            'faculty_bins_url': reverse(
                'admin_staff_portal:faculty_submission_bins_view',
                args=[submission.faculty.id]
            )
        })

    return JsonResponse({
        'faculty_count': data['faculty_count'],
        'submitted_count': data['submitted_count'],
        'completed_reviews_count': data['completed_reviews_count'],
        'under_review_count': data['under_review_count'],
        'returned_count': data['returned_count'],
        'pending_review_count': data['pending_review_count'],
        
        'review_progress': data['review_progress'],
        'pending_review_progress': data['pending_review_progress'],
        
        'submission_trends': data['submission_trends'],
        'documents_overview': documents_overview,
        
        'compliance_by_department': data['compliance_by_department'],
    })


@access_required('access_staff_dashboard')
@require_http_methods(['GET'])
def reviewer_dashboard_view(request):
    response = _selected_dashboard_redirect(
        request,
        User.DashboardChoice.REVIEWER,
    )
    if response:
        return response

    context = get_reviewer_dashboard_data()
    context['current_academic_year'] = current_academic_year()
    context['current_period'] = _get_current_active_period()

    return render(request, 'admin_staff_portal/core/reviewer_dashboard.html', context)
