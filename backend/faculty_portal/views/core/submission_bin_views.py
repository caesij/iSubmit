from core.document_preview import document_preview_response
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from accounts.decorators import access_required
from submissions.forms import MAX_UPLOAD_SIZE, MAX_UPLOAD_SIZE_ERROR_MESSAGE
from faculty_portal.helpers.submission_bin import (
    UPLOAD_PAGE,
    cancel_extraction,
    delete_file_after_commit,
    dispatch_pending_extractions,
    load_upload_rows,
    is_extraction_stale,
    process_submission,
    retry_extraction,
    save_draft_form
)

from submissions.models import (
    DocumentMetadata,
    DocumentSubmission,
    DraftUpload,
    UploadSlot
)

TEMPLATE_DIR = 'faculty_portal/core/submission_bin'


@access_required('access_faculty_submission_bin')
@require_http_methods(['GET'])
def submission_bin_data_view(request):
    response = render(
        request,
        f'{TEMPLATE_DIR}/_upload_rows.html',
        {'rows': load_upload_rows(request.user)},
    )
    
    response['Cache-Control'] = 'no-store'
    
    return response


@access_required('access_faculty_submission_bin')
@require_http_methods(['GET', 'POST'])
def submission_bins_view(request):
    if request.method == 'POST' and request.POST.get('action') == 'submit':
        if not request.user.has_perm('accounts.submit_documents'):
            raise PermissionDenied('You do not have permission to submit documents.')
        return process_submission(request)

    context = {
        'rows': load_upload_rows(request.user),
        'max_upload_size': MAX_UPLOAD_SIZE,
        'max_upload_size_error_message': MAX_UPLOAD_SIZE_ERROR_MESSAGE,
    }

    return render(request, f'{TEMPLATE_DIR}/upload_files.html', context)


@access_required('access_faculty_submission_bin', 'upload_documents')
@require_http_methods(['POST'])
def attach_document(request, slot_id):
    slot = get_object_or_404(
        UploadSlot.objects.active().select_related('requirement'),
        pk=slot_id,
        faculty=request.user
    )

    draft, _ = DraftUpload.objects.select_related('requirement').get_or_create(
        slot=slot,
        defaults={'faculty': request.user, 'requirement': slot.requirement}
    )

    return save_draft_form(
        request,
        draft,
        success_message='File attached successfully.',
    )


@access_required('access_faculty_submission_bin', 'replace_documents')
@require_http_methods(['POST'])
def replace_document(request, document_id):
    draft = get_object_or_404(
        DraftUpload.objects.select_related('requirement'),
        pk=document_id,
        faculty=request.user
    )

    return save_draft_form(
        request,
        draft,
        success_message='File replaced successfully.',
    )


@access_required('access_faculty_submission_bin', 'remove_documents')
@require_http_methods(['POST'])
def remove_document(request, document_id):
    draft = get_object_or_404(
        DraftUpload,
        pk=document_id,
        faculty=request.user
    )

    if not draft.draft_file:
        messages.info(request, 'There is no file to remove.')
        return redirect(UPLOAD_PAGE)

    old_file_name = draft.draft_file.name
    old_storage = draft.draft_file.storage
    metadata = DocumentMetadata.objects.filter(draft=draft).first()
    if metadata:
        cancel_extraction(metadata.pk, metadata.text_extraction_request_id)

    with transaction.atomic():
        DocumentMetadata.objects.filter(draft=draft).delete()
        delete_file_after_commit(old_storage, old_file_name)
        draft.delete()
        transaction.on_commit(lambda: dispatch_pending_extractions(request.user.pk))

    messages.success(request, 'File removed successfully.')
    
    return redirect(UPLOAD_PAGE)


@access_required('access_faculty_submission_bin', 'retry_document_extraction')
@require_http_methods(['POST'])
def retry_document_extraction(request, document_id):
    draft = get_object_or_404(
        DraftUpload.objects.select_related('requirement'),
        pk=document_id,
        faculty=request.user
    )

    if not draft.draft_file:
        messages.error(request, 'Upload a file before retrying document processing.')
        return redirect(UPLOAD_PAGE)

    metadata = DocumentMetadata.objects.filter(draft=draft).only(
        'text_extraction_status',
        'validation_status',
        'updated_at',
    ).first()
    can_retry = bool(
        (draft.requirement.text_extraction_enabled or draft.requirement.validation_enabled)
        and metadata
        and (
            metadata.text_extraction_status == DocumentMetadata.TextExtractionStatus.FAILED
            or metadata.validation_status == DocumentMetadata.ValidationStatus.FAILED
            or is_extraction_stale(metadata)
        )
    )
    if not can_retry:
        messages.info(request, 'Document processing does not currently need a retry.')
        return redirect(UPLOAD_PAGE)

    retry_extraction(draft)
    messages.success(request, 'Document processing was queued again.')
    
    return redirect(UPLOAD_PAGE)


@access_required('access_faculty_submission_bin', 'resubmit_documents')
@require_http_methods(['POST'])
def resubmit_document(request, submission_id):
    submission = get_object_or_404(
        DocumentSubmission.objects.select_related('requirement'),
        pk=submission_id,
        faculty=request.user,
        status=DocumentSubmission.SubmissionStatus.NEEDS_REVISION,
    )

    draft, _ = DraftUpload.objects.select_related('requirement').get_or_create(
        slot_id=submission.slot_id,
        defaults={'faculty': request.user, 'requirement': submission.requirement},
    )

    return save_draft_form(
        request,
        draft,
        success_message='Replacement file uploaded. Submit it from its row when it is ready.',
    )


@access_required('access_faculty_submission_bin')
@require_http_methods(['POST'])
def mark_document_reviewed(request, document_id):
    draft = get_object_or_404(
        DraftUpload.objects.select_related('requirement'),
        pk=document_id,
        faculty=request.user,
    )

    if not draft.draft_file or not draft.requirement.validation_enabled:
        messages.error(request, 'This document does not require an NLP review.')
        return redirect('faculty_portal:view_uploaded_document', document_id=draft.pk)

    metadata = DocumentMetadata.objects.filter(draft=draft).first()
    if (
        metadata is None
        or metadata.text_extraction_status != DocumentMetadata.TextExtractionStatus.COMPLETED
        or metadata.validation_status != DocumentMetadata.ValidationStatus.COMPLETED
    ):
        messages.error(request, 'NLP processing must finish before this document can be marked as reviewed.')
        return redirect('faculty_portal:view_uploaded_document', document_id=draft.pk)

    if metadata.faculty_reviewed_at:
        messages.info(request, 'This document has already been marked as reviewed.')
    else:
        metadata.faculty_reviewed_at = timezone.now()
        metadata.save(update_fields=['faculty_reviewed_at', 'updated_at'])
        messages.success(request, 'Document marked as reviewed. You can now submit it from the Submission Bin.')

    return redirect('faculty_portal:view_uploaded_document', document_id=draft.pk)


@access_required('access_faculty_submission_bin')
@require_http_methods(['GET'])
def view_document(request, document_id):
    uploaded_document = get_object_or_404(
        DraftUpload.objects.select_related(
            'requirement__period', 'document_metadata', 'slot__course', 'slot__program'
        ),
        pk=document_id,
        faculty=request.user
    )

    if request.GET.get('preview') == '1':
        return document_preview_response(request, uploaded_document.draft_file)

    context = {
        'uploaded_document': uploaded_document,
        'metadata': getattr(uploaded_document, 'document_metadata', None),
    }
    context['can_mark_reviewed'] = bool(
        context['metadata']
        and uploaded_document.requirement.validation_enabled
        and context['metadata'].text_extraction_status == DocumentMetadata.TextExtractionStatus.COMPLETED
        and context['metadata'].validation_status == DocumentMetadata.ValidationStatus.COMPLETED
        and context['metadata'].faculty_reviewed_at is None
    )

    return render(request, f'{TEMPLATE_DIR}/view_uploaded_document.html', context)
