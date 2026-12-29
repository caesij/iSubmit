from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from role_management.models import Role
from submissions.models import DocumentSubmission
from submissions.querysets import compliance_document_queryset
from submissions.helpers import get_target_faculty_queryset
from admin_staff_portal.services.department_compliance import get_compliance_by_department
from admin_staff_portal.services.submission_trends import get_submission_trends

User = get_user_model()


def get_reviewer_dashboard_data():
    faculty_count = User.objects.filter(
        role__code=Role.Code.FACULTY,
        role__is_default=True,
        is_active=True,
    ).count()

    activity_submissions = DocumentSubmission.objects.all()
    submissions = compliance_document_queryset().select_related(
        'faculty',
        'faculty__faculty_profile',
        'requirement__period',
        'slot__program',
        'slot__course',
    )
    
    pending_review_statuses = [
        DocumentSubmission.SubmissionStatus.SUBMITTED,
        DocumentSubmission.SubmissionStatus.RESUBMITTED,
        DocumentSubmission.SubmissionStatus.UNDER_REVIEW
    ]
    
    reviewed_statuses = [
        DocumentSubmission.SubmissionStatus.PENDING_APPROVAL,
        DocumentSubmission.SubmissionStatus.APPROVED
    ]
    
    counts = submissions.aggregate(
        submitted=Count('pk'),
        completed_reviews=Count('pk', filter=Q(status__in=reviewed_statuses)),
        under_review=Count(
            'pk',
            filter=Q(status=DocumentSubmission.SubmissionStatus.UNDER_REVIEW),
        ),
        returned=Count(
            'pk',
            filter=Q(status=DocumentSubmission.SubmissionStatus.NEEDS_REVISION),
        ),
        pending_review=Count('pk', filter=Q(status__in=pending_review_statuses)),
    )
    submitted_count = counts['submitted']
    completed_reviews_count = counts['completed_reviews']
    under_review_count = counts['under_review']
    returned_count = counts['returned']
    pending_review_count = counts['pending_review']

    review_total = completed_reviews_count + pending_review_count

    review_progress = round((completed_reviews_count / review_total) * 100) if review_total else 0
    pending_review_progress = 100 - review_progress if review_total else 0

    documents_overview = (
        submissions
        .filter(
            faculty__role__code=Role.Code.FACULTY,
            faculty__role__is_default=True,
            faculty__is_active=True,
            status__in=[
                DocumentSubmission.SubmissionStatus.PENDING_APPROVAL,
                DocumentSubmission.SubmissionStatus.SUBMITTED,
                DocumentSubmission.SubmissionStatus.RESUBMITTED,
                DocumentSubmission.SubmissionStatus.NEEDS_REVISION,
            ]
        )
        .order_by('-initially_submitted_at')[:5]
    )

    trends = get_submission_trends(activity_submissions)

    return {
        'faculty_count': faculty_count,
        'completed_reviews_count': completed_reviews_count,
        'submitted_count': submitted_count,
        'under_review_count': under_review_count,
        'returned_count': returned_count,
        'pending_review_count': pending_review_count,
        
        'review_progress': review_progress,
        'pending_review_progress': pending_review_progress,
        
        'documents_overview': documents_overview,
        'submission_trends': trends,
        
        'compliance_by_department': get_compliance_by_department(get_target_faculty_queryset()),
    }
