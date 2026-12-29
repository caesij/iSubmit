from django.db.models import Count, F, Q
from submissions.helpers import annotate_upload_progress, get_target_faculty_queryset
from submissions.models import DocumentSubmission, Requirement
from submissions.querysets import compliance_document_queryset
from admin_staff_portal.services.department_compliance import get_compliance_by_department
from admin_staff_portal.services.submission_trends import get_submission_trends

Status = DocumentSubmission.SubmissionStatus


def get_management_dashboard_data():
    faculty = get_target_faculty_queryset()
    faculty_count = faculty.count()

    activity_submissions = DocumentSubmission.objects.all()
    submissions = compliance_document_queryset()

    counts = submissions.aggregate(
        approved=Count('id', filter=Q(status=Status.APPROVED)),
        pending_approval=Count('id', filter=Q(status=Status.PENDING_APPROVAL)),
        submitted=Count('id', filter=Q(status__in=[
            Status.SUBMITTED,
            Status.RESUBMITTED,
            Status.UNDER_REVIEW,
            Status.PENDING_APPROVAL,
            Status.APPROVED,
        ])),
    )

    fully_compliant_count, in_progress_count, not_submitted_count = get_compliance_counts(faculty)

    documents_overview = (
        submissions
        .filter(
            faculty__in=faculty,
            status__in=[
                Status.APPROVED,
                Status.SUBMITTED,
                Status.RESUBMITTED,
                Status.PENDING_APPROVAL,
            ]
        )
        .select_related(
            'faculty',
            'faculty__faculty_profile',
            'requirement__period',
            'slot__course',
            'slot__program',
        )
        .order_by('-initially_submitted_at')[:5]
    )

    return {
        'faculty_count': faculty_count,
        'approved_count': counts['approved'],
        'submitted_count': counts['submitted'],
        'pending_approval_count': counts['pending_approval'],
        'active_requirement_count': Requirement.objects.active().count(),

        'fully_compliant_count': fully_compliant_count,
        'in_progress_count': in_progress_count,
        'not_submitted_count': not_submitted_count,

        'fully_compliant_percentage': percentage(fully_compliant_count, faculty_count),
        'in_progress_percentage': percentage(in_progress_count, faculty_count),
        'not_submitted_percentage': percentage(not_submitted_count, faculty_count),

        'documents_overview': documents_overview,
        'submission_trends': get_submission_trends(activity_submissions),
        
        'compliance_by_department': get_compliance_by_department(faculty),
    }


def percentage(count, total):
    return round(count / total * 100) if total else 0


def get_compliance_counts(faculty):
    # Returns (fully compliant, in progress, not submitted) as numbers of faculty members

    # fully compliant: every upload they owe is submitted
    # in progress:     some of the uploads they owe are submitted, not all
    # not submitted:   none of the uploads they owe is submitted
    
    # Faculty who owe no uploads are skipped
    
    counts = annotate_upload_progress(faculty).aggregate(
        fully_compliant=Count(
            'pk',
            filter=Q(total_count__gt=0, submitted_count=F('total_count')),
        ),
        in_progress=Count(
            'pk',
            filter=Q(total_count__gt=0, submitted_count__gt=0)
            & ~Q(submitted_count=F('total_count')),
        ),
        not_submitted=Count(
            'pk',
            filter=Q(total_count__gt=0, submitted_count=0),
        ),
    )
    return (
        counts['fully_compliant'],
        counts['in_progress'],
        counts['not_submitted'],
    )
