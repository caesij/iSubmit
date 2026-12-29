from core.document_preview import document_preview_response
from django.contrib import messages
from django.db.models import Count, Q
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.template.loader import render_to_string
from django.views.decorators.http import require_http_methods

from accounts.decorators import access_required
from admin_staff_portal.helpers.doc_repo_search import order_by_submitted_at, search_documents
from submissions.models import DocumentMetadata, DocumentSubmission
from submissions.helpers import get_submission_return_remarks
from submissions.querysets import active_document_queryset, compliance_document_queryset

TEMPLATE_DIR = 'faculty_portal/core/my_submissions'
RELATED_DOCUMENT_FIELDS = (
    'requirement__period',
    'slot__program',
    'slot__course',
    'reviewed_by',
    'approved_by',
)


def _faculty_submissions(user):
    return (
        active_document_queryset()
        .filter(faculty=user)
        .select_related(*RELATED_DOCUMENT_FIELDS)
    )


def _submission_filters(request, queryset):
    status = request.GET.get('status', '').strip()
    if status in DocumentSubmission.SubmissionStatus.values:
        queryset = queryset.filter(status=status)

    query = request.GET.get('q', '').strip()
    if query:
        queryset = search_documents(queryset, query)

    sort_by = request.GET.get('sort', 'newest')
    if not query:
        if sort_by == 'deadline':
            queryset = queryset.annotate(
                effective_submitted_at=Coalesce('resubmitted_at', 'initially_submitted_at')
            ).order_by('requirement__period__deadline', '-effective_submitted_at')
        else:
            queryset = order_by_submitted_at(queryset, sort_by)

    return queryset


def _submission_stats(queryset):
    return queryset.aggregate(
        total_submitted=Count('id'),
        under_review=Count('id', filter=Q(status=DocumentSubmission.SubmissionStatus.UNDER_REVIEW)),
        approved=Count('id', filter=Q(status=DocumentSubmission.SubmissionStatus.APPROVED)),
        returned=Count('id', filter=Q(status=DocumentSubmission.SubmissionStatus.NEEDS_REVISION)),
    )


@access_required('access_my_submissions')
@require_http_methods(['GET'])
def submissions_list(request):
    all_submissions = _faculty_submissions(request.user)
    
    if not all_submissions.exists():
        messages.info(request, 'No recent submission to show')

    context = {
        'submitted_documents': _submission_filters(request, all_submissions),
        'stats': _submission_stats(compliance_document_queryset(all_submissions)),
        'status_choices': DocumentSubmission.SubmissionStatus.choices,
        'search_query': request.GET.get('q', '').strip(),
    }
    
    return render(request, f'{TEMPLATE_DIR}/submissions_list.html', context)


@access_required('access_my_submissions')
@require_http_methods(['GET'])
def submissions_data_view(request):
    all_submissions = _faculty_submissions(request.user)
    submitted_documents = _submission_filters(request, all_submissions)
    
    rows_html = render_to_string(
        f'{TEMPLATE_DIR}/_submission_rows.html',
        {'submitted_documents': submitted_documents},
        request=request,
    )
    
    response = JsonResponse({
        'stats': _submission_stats(compliance_document_queryset(all_submissions)),
        'rows_html': rows_html,
    })
    
    response['Cache-Control'] = 'no-store'
    
    return response


@access_required('access_my_submissions')
@require_http_methods(['GET'])
def view_my_submitted_document(request, document_id):
    submitted_document = get_object_or_404(
        _faculty_submissions(request.user).prefetch_related('revisions__reviews__reviewed_by'),
        pk=document_id,
    )
    
    if request.GET.get('preview') == '1':
        return document_preview_response(request, submitted_document.document_file)

    context = {
        'submitted_document': submitted_document,
        'metadata': DocumentMetadata.objects.filter(submission=submitted_document).order_by('-version_number').first(),
        'return_remarks': get_submission_return_remarks(submitted_document),
    }
    
    return render(request, f'{TEMPLATE_DIR}/view_my_submitted_document.html', context)
