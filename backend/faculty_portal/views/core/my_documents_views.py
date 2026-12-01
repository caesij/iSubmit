from core.document_preview import document_preview_response
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from faculty_portal.helpers.my_documents import _render_repository
from accounts.decorators import access_required
from submissions.models import DocumentMetadata, DocumentSubmission
from submissions.helpers import get_submission_return_remarks
from submissions.querysets import active_document_queryset

TEMPLATE_DIR = 'faculty_portal/core/my_documents'


@access_required('access_my_documents')
@require_http_methods(['GET'])
def all_documents_view(request):
    submissions = active_document_queryset().filter(
        faculty=request.user,
        status=DocumentSubmission.SubmissionStatus.APPROVED
    ).select_related(
        'requirement__period',
        'slot__program',
        'slot__course',
    )

    return _render_repository(
        request, submissions,
        f'{TEMPLATE_DIR}/all_documents.html',
        request.GET.get('academic_year', ''),
        request.GET.get('document_type', '')
    )


@access_required('access_my_documents')
@require_http_methods(['GET'])
def pinned_documents_view(request):
    submissions = active_document_queryset().filter(
        faculty=request.user,
        status=DocumentSubmission.SubmissionStatus.APPROVED,
        is_pinned=True
    ).select_related(
        'requirement__period',
        'slot__program',
        'slot__course',
    )

    return _render_repository(
        request, submissions,
        f'{TEMPLATE_DIR}/pinned_documents.html',
        request.GET.get('academic_year', ''),
        request.GET.get('document_type', '')
    )


@access_required('access_my_documents', 'toggle_document_pin')
@require_http_methods(['POST'])
def toggle_pin_view(request, document_id):
    document = get_object_or_404(
        active_document_queryset(),
        pk=document_id,
        faculty=request.user,
        status=DocumentSubmission.SubmissionStatus.APPROVED,
    )

    document.is_pinned = not document.is_pinned
    document.save(update_fields=['is_pinned'])
    
    return redirect(request.META.get('HTTP_REFERER', 'faculty_portal:all_documents'))


@access_required('access_my_documents')
@require_http_methods(['GET'])
def document_file_view(request, document_id, source='all'):
    document = get_object_or_404(
        active_document_queryset().select_related(
            'requirement__period',
            'slot__program',
            'slot__course',
            'reviewed_by',
            'approved_by',
        ).prefetch_related('revisions__reviews__reviewed_by'),
        pk=document_id,
        faculty=request.user,
        status=DocumentSubmission.SubmissionStatus.APPROVED
    )

    if request.GET.get('preview') == '1':
        return document_preview_response(request, document.document_file)

    if source == 'pinned':
        back_url_name, breadcrumb_label = 'faculty_portal:pinned_documents', 'Pinned Documents'
    else:
        back_url_name, breadcrumb_label = 'faculty_portal:all_documents', 'All Documents'

    context = {
        'document': document,
        'metadata': DocumentMetadata.objects.filter(
            submission=document
        ).order_by('-version_number').first(),
        'back_url_name': back_url_name,
        'breadcrumb_label': breadcrumb_label,
        'return_remarks': get_submission_return_remarks(document),
    }

    return render(request, f'{TEMPLATE_DIR}/document_file_view.html', context)
