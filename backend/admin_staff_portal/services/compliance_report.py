from django.db.models import Count, Q
from django.utils import timezone

from admin_staff_portal.services.department_compliance import get_compliance_by_department
from submissions.helpers import annotate_upload_progress, get_target_faculty_queryset
from submissions.models import DocumentSubmission, Requirement, StatusModel, UploadSlot
from submissions.querysets import active_document_queryset

Status = DocumentSubmission.SubmissionStatus


def get_compliance_report_data():
    faculty = get_target_faculty_queryset().order_by('last_name', 'first_name')
    faculty_rows = list(
        annotate_upload_progress(faculty)
        .values(
            'employee_ID',
            'first_name',
            'middle_name',
            'last_name',
            'email',
            'total_count',
            'submitted_count',
            'approved_count',
        )
    )

    # Calculate labels and totals in one pass over the faculty result set
    summary = {
        'faculty_with_requirements': 0,
        'fully_compliant_count': 0,
        'in_progress_count': 0,
        'not_submitted_count': 0,
        'fully_approved_count': 0,
    }

    for faculty_row in faculty_rows:
        total = faculty_row['total_count']
        submitted = faculty_row['submitted_count']
        approved = faculty_row['approved_count']

        if not total:
            faculty_row['report_status'] = 'No active requirements'
            continue

        summary['faculty_with_requirements'] += 1

        if submitted == total:
            faculty_row['report_status'] = 'Fully compliant'
            summary['fully_compliant_count'] += 1
        elif submitted:
            faculty_row['report_status'] = 'In progress'
            summary['in_progress_count'] += 1
        else:
            faculty_row['report_status'] = 'Not submitted'
            summary['not_submitted_count'] += 1

        if approved == total:
            summary['fully_approved_count'] += 1

    faculty_count = len(faculty_rows)

    required_slots = UploadSlot.objects.active().required().aggregate(
        total=Count('pk'),
        completed=Count(
            'submission',
            filter=~Q(submission__status=Status.NEEDS_REVISION),
        ),
    )
    
    active_requirements = Requirement.objects.active().filter(
        period__status=StatusModel.ReqStatus.ACTIVE
    )
    
    requirement_counts = active_requirements.aggregate(
        total=Count('pk'),
        required=Count('pk', filter=Q(is_required=True)),
    )

    documents = active_document_queryset()
    document_counts = documents.aggregate(
        total_submitted=Count('pk'),
        submitted=Count('pk', filter=Q(status=Status.SUBMITTED)),
        resubmitted=Count('pk', filter=Q(status=Status.RESUBMITTED)),
        approved=Count('pk', filter=Q(status=Status.APPROVED)),
        under_review=Count('pk', filter=Q(status=Status.UNDER_REVIEW)),
        pending_approval=Count('pk', filter=Q(status=Status.PENDING_APPROVAL)),
        needs_revision=Count('pk', filter=Q(status=Status.NEEDS_REVISION)),
    )

    return {
        'generated_at': timezone.localtime(),
        'faculty_count': faculty_count,
        **summary,
        'no_requirements_count': faculty_count - summary['faculty_with_requirements'],
        'fully_compliant_percentage': _percentage(summary['fully_compliant_count'], faculty_count),
        'in_progress_percentage': _percentage(summary['in_progress_count'], faculty_count),
        'not_submitted_percentage': _percentage(summary['not_submitted_count'], faculty_count),
        'active_requirement_count': requirement_counts['total'],
        'active_required_requirement_count': requirement_counts['required'],
        'total_required_slots': required_slots['total'],
        'completed_required_slots': required_slots['completed'],
        'outstanding_required_slots': required_slots['total'] - required_slots['completed'],
        'document_counts': document_counts,
        'faculty_rows': faculty_rows,
        'compliance_by_program': get_compliance_by_department(faculty),
    }


def _percentage(count, total):
    return round(count / total * 100, 1) if total else 0
