from datetime import timedelta
import logging
import mimetypes
from pathlib import Path

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Max, Q
from django.shortcuts import redirect
from django.utils import timezone
from django.urls import reverse

from admin_staff_portal.realtime import (
    refresh_management_dashboard,
    refresh_reviewer_dashboard,
    refresh_submission_pages
)

from faculty_portal.realtime import refresh_faculty_dashboard, refresh_faculty_submission_bin
from notifications.services import notify_role_subscribers
from notifications.models import NotificationPreference
from submissions.forms import DraftUploadForm

from submissions.models import (
    DocumentMetadata,
    DocumentRevision,
    DocumentSubmission,
    DraftUpload,
    UploadSlot
)

logger = logging.getLogger(__name__)
User = get_user_model()

UPLOAD_PAGE = 'faculty_portal:upload_files'
TextExtraction = DocumentMetadata.TextExtractionStatus
ValidationStatus = DocumentMetadata.ValidationStatus
QUEUE_FAILURE_ERROR = ('We could not start preparing this document. Please try uploading it again.')
STALE_EXTRACTION_AFTER = timedelta(minutes=10)


# ---------------------------------------------------------------------------
# Storage helpers
# ---------------------------------------------------------------------------

def delete_stored_file(storage, file_name):
    if not storage or not file_name:
        return
    try:
        storage.delete(file_name)
    except Exception:
        logger.exception('Could not delete file %s from storage.', file_name)


def delete_file_after_commit(storage, file_name):
    transaction.on_commit(lambda: delete_stored_file(storage, file_name))


def _is_pdf(filename):
    return Path(filename).suffix.lower() == '.pdf'


def _supports_direct_extraction(filename):
    return Path(filename).suffix.lower() in {'.pdf', '.docx', '.xlsx'}


def _stored_file_size(draft):
    try:
        return draft.draft_file.storage.size(draft.draft_file.name)
    except Exception:
        logger.exception('Could not read the uploaded file size from storage.')
        return None


# ---------------------------------------------------------------------------
# Document metadata (text extraction and validation state for a draft)
# ---------------------------------------------------------------------------

def _build_metadata_values(draft, uploaded_file=None):
    requirement = draft.requirement

    if uploaded_file is not None:
        filename = Path(uploaded_file.name).name
        content_type = getattr(uploaded_file, 'content_type', '')
        file_size = getattr(uploaded_file, 'size', None)
    else:
        filename = Path(draft.draft_file.name).name
        content_type = mimetypes.guess_type(filename)[0] or ''
        file_size = _stored_file_size(draft)

    if not requirement.text_extraction_enabled and not requirement.validation_enabled:
        text_extraction_status, text_extraction_error = TextExtraction.NOT_REQUIRED, ''
    elif requirement.text_extraction_enabled or (
        requirement.validation_enabled and _supports_direct_extraction(filename)
    ):
        text_extraction_status, text_extraction_error = TextExtraction.PENDING, ''
    elif not _supports_direct_extraction(filename):
        text_extraction_status, text_extraction_error = (
            TextExtraction.FAILED,
            'This file type does not support text extraction.'
        )
    else:
        text_extraction_status, text_extraction_error = TextExtraction.FAILED, ''

    return {
        'faculty_id': draft.faculty_id,
        'requirement_id': draft.requirement_id,
        'draft_id': draft.pk,
        'submission_id': None,
        'version_number': 1,
        'original_filename': filename,
        'storage_file_name': draft.draft_file.name,
        'content_type': content_type or '',
        'file_size': file_size,
        'page_count': None,
        'text_extraction_status': text_extraction_status,
        'extracted_text': '',
        'text_extraction_error': text_extraction_error,
        'text_extraction_completed_at': None,
        'validation_status': (
            ValidationStatus.PENDING
            if requirement.validation_enabled
            else ValidationStatus.NOT_REQUIRED
        ),
        'validation_result': {},
        'validation_error': '',
        'validation_completed_at': None,
        'faculty_reviewed_at': None,
    }


def _needs_full_reset(draft, metadata):
    if metadata is None or metadata.storage_file_name != draft.draft_file.name:
        return True

    requires_extraction = (
        draft.requirement.text_extraction_enabled
        or draft.requirement.validation_enabled
    )

    queue_failed = metadata.text_extraction_error in {
        QUEUE_FAILURE_ERROR,
        'Document text extraction could not be queued. Replace the file or contact support.'
    }

    return (
        (requires_extraction and metadata.text_extraction_status == TextExtraction.NOT_REQUIRED)
        or (not requires_extraction and metadata.text_extraction_status != TextExtraction.NOT_REQUIRED)
        or (requires_extraction and metadata.text_extraction_status == TextExtraction.FAILED and queue_failed)
        or is_extraction_stale(metadata)
    )


def is_extraction_stale(metadata):
    if not metadata or metadata.text_extraction_status not in (
        TextExtraction.PENDING,
        TextExtraction.PROCESSING,
    ):
        return False
    return metadata.updated_at <= timezone.now() - STALE_EXTRACTION_AFTER


def _metadata_is_current(draft, metadata):
    return not _needs_full_reset(draft, metadata) and not _needs_validation_pending(draft, metadata)


def _needs_validation_pending(draft, metadata):
    return (
        draft.requirement.validation_enabled
        and metadata
        and metadata.validation_status == ValidationStatus.NOT_REQUIRED
    )


def _reset_metadata(draft, metadata, uploaded_file):
    values = _build_metadata_values(draft, uploaded_file)

    if metadata is None:
        return DocumentMetadata.objects.create(**values)

    values['text_extraction_request_id'] = metadata.text_extraction_request_id + 1
    for field, value in values.items():
        setattr(metadata, field, value)
    metadata.save()
    return metadata


def ensure_document_metadata(draft, uploaded_file=None, force_reset=False, metadata=None):
    if not draft or not draft.draft_file:
        return None, False

    metadata = metadata or DocumentMetadata.objects.filter(draft=draft).first()

    if force_reset or _needs_full_reset(draft, metadata):
        if metadata and is_extraction_stale(metadata):
            cancel_extraction(
                metadata.pk,
                metadata.text_extraction_request_id,
            )
        metadata = _reset_metadata(draft, metadata, uploaded_file)
        return metadata, metadata.text_extraction_status == TextExtraction.PENDING

    if _needs_validation_pending(draft, metadata):
        metadata.validation_status = ValidationStatus.PENDING
        metadata.validation_result = {}
        metadata.validation_error = ''
        metadata.validation_completed_at = None
        metadata.faculty_reviewed_at = None
        metadata.save(update_fields=[
            'validation_status', 'validation_result', 'validation_error',
            'validation_completed_at', 'faculty_reviewed_at', 'updated_at',
        ])

    return metadata, False


# ---------------------------------------------------------------------------
# Document extraction scheduling
# ---------------------------------------------------------------------------

def _mark_enqueue_failed(metadata_id, request_id):
    metadata = (
        DocumentMetadata.objects
        .filter(pk=metadata_id, text_extraction_request_id=request_id, draft__isnull=False)
        .select_related('faculty')
        .first()
    )
    if not metadata:
        return

    metadata.text_extraction_status = TextExtraction.FAILED
    metadata.text_extraction_error = QUEUE_FAILURE_ERROR
    metadata.text_extraction_completed_at = timezone.now()
    metadata.save(update_fields=['text_extraction_status', 'text_extraction_error', 'text_extraction_completed_at', 'updated_at'])

    try:
        refresh_faculty_submission_bin(metadata.faculty)
    except Exception:
        logger.exception('Could not refresh the faculty Submission Bin.')


def _extraction_task_id(metadata_id, request_id):
    return f'extraction-{metadata_id}-{request_id}'


def _enqueue_extraction(metadata_id, request_id):
    try:
        from submissions.tasks import process_document_extraction
        process_document_extraction.apply_async(
            args=[str(metadata_id), str(request_id)],
            task_id=_extraction_task_id(metadata_id, request_id),
        )
    except Exception:
        logger.exception('Could not queue document extraction for metadata record %s.', metadata_id)
        faculty_id = (
            DocumentMetadata.objects
            .filter(pk=metadata_id)
            .values_list('faculty_id', flat=True)
            .first()
        )
        _mark_enqueue_failed(metadata_id, request_id)
        if faculty_id:
            dispatch_pending_extractions(faculty_id)


def schedule_extraction(metadata):
    if not metadata or metadata.text_extraction_status != TextExtraction.PENDING:
        return
    transaction.on_commit(
        lambda: dispatch_pending_extractions(metadata.faculty_id)
    )


def dispatch_pending_extractions(faculty_id):
    with transaction.atomic():
        User.objects.select_for_update().get(pk=faculty_id)
        if DocumentMetadata.objects.filter(
            faculty_id=faculty_id,
            draft__isnull=False,
            text_extraction_status=TextExtraction.PROCESSING,
        ).exists():
            return
        metadata = (
            DocumentMetadata.objects
            .select_for_update()
            .filter(
                faculty_id=faculty_id,
                draft__isnull=False,
                draft__draft_file__isnull=False,
                text_extraction_status=TextExtraction.PENDING,
            )
            .order_by('updated_at', 'created_at', 'pk')
            .first()
        )
        if not metadata:
            return
        metadata.text_extraction_status = TextExtraction.PROCESSING
        metadata.save(update_fields=['text_extraction_status', 'updated_at'])
        metadata_id = metadata.pk
        request_id = metadata.text_extraction_request_id
    _enqueue_extraction(metadata_id, request_id)


def cancel_extraction(metadata_id, request_id):
    try:
        from config.celery import app
        app.control.revoke(
            _extraction_task_id(metadata_id, request_id),
            terminate=True,
            signal='SIGTERM',
        )
        return True
    except Exception:
        logger.exception(
            'Could not cancel extraction task for metadata record %s.',
            metadata_id,
        )
    return False


def _enqueue_validation(metadata_id, request_id):
    try:
        from submissions.tasks import process_document_validation
        process_document_validation.delay(str(metadata_id), str(request_id))
    except Exception:
        logger.exception('Could not queue document validation for metadata record %s.', metadata_id)


def schedule_validation(metadata):
    if not metadata or metadata.validation_status != ValidationStatus.PENDING:
        return
    if metadata.text_extraction_status != TextExtraction.COMPLETED:
        return
    transaction.on_commit(
        lambda: _enqueue_validation(metadata.pk, metadata.text_extraction_request_id)
    )


def run_extraction(draft):
    metadata, should_enqueue = ensure_document_metadata(draft)
    if should_enqueue:
        schedule_extraction(metadata)
    else:
        schedule_validation(metadata)
    return metadata


def retry_extraction(draft):
    metadata, should_enqueue = ensure_document_metadata(
        draft,
        force_reset=True,
    )
    if should_enqueue:
        schedule_extraction(metadata)
    else:
        schedule_validation(metadata)
    return metadata


# ---------------------------------------------------------------------------
# Loading data for the Submission Bin page
# ---------------------------------------------------------------------------


def get_available_slots(user, slot_ids=None):
    slots = (
        UploadSlot.objects.active()
        .filter(faculty=user)
        .filter(
            Q(submission__isnull=True)
            | Q(submission__status=DocumentSubmission.SubmissionStatus.NEEDS_REVISION)
        )
        .select_related('requirement__period', 'course', 'program')
    )
 
    if slot_ids is not None:
        slots = slots.filter(id__in=slot_ids)
 
    return list(slots.order_by(
        'requirement__period__deadline', 'requirement__order', 'course__code', 'year_level', 'section'
    ))


def _load_drafts_with_metadata(user, slots):
    drafts = list(
        DraftUpload.objects
        .filter(faculty=user, slot__in=slots)
        .select_related('requirement__period')
    )
 
    metadata_by_draft = {
        m.draft_id: m
        for m in DocumentMetadata.objects.filter(draft_id__in=[d.pk for d in drafts])
    }
 
    for draft in drafts:
        if not draft.draft_file:
            DocumentMetadata.objects.filter(draft_id=draft.pk).delete()
            metadata_by_draft.pop(draft.pk, None)
            continue
        metadata = metadata_by_draft.get(draft.pk)
        if _metadata_is_current(draft, metadata):
            continue
        metadata, should_enqueue = ensure_document_metadata(draft, metadata=metadata)
        metadata_by_draft[draft.pk] = metadata
        if should_enqueue:
            schedule_extraction(metadata)
        else:
            schedule_validation(metadata)
 
    return {d.slot_id: d for d in drafts}, metadata_by_draft


def _load_needs_revision(user, slots, include_history):
    submissions = (
        DocumentSubmission.objects
        .filter(
            faculty=user,
            slot__in=slots,
            status=DocumentSubmission.SubmissionStatus.NEEDS_REVISION
        )
        .select_related('requirement__period')
    )
    
    if include_history:
        submissions = submissions.prefetch_related('revisions__reviews')
        
    return {s.slot_id: s for s in submissions}


def build_rows(user, slots, include_history=True):
    drafts, metadata_by_draft = _load_drafts_with_metadata(user, slots)
    returned = _load_needs_revision(user, slots, include_history)
 
    rows = []
    
    for slot in slots:
        draft = drafts.get(slot.id)
        submission = returned.get(slot.id)
        metadata = metadata_by_draft.get(draft.pk) if draft else None
        row = {
            'slot': slot,
            'requirement': slot.requirement,
            'draft': draft,
            'metadata': metadata,
            'submission': submission,
            'needs_revision_submission': submission,
            'is_resubmission': submission is not None,
            'is_ready': bool(draft and draft.draft_file),
            'needs_faculty_review': bool(
                slot.requirement.validation_enabled
                and metadata
                and metadata.text_extraction_status == TextExtraction.COMPLETED
                and metadata.validation_status == ValidationStatus.COMPLETED
                and metadata.faculty_reviewed_at is None
            ),
            'is_processing': bool(
                draft
                and draft.draft_file
                and (
                    slot.requirement.text_extraction_enabled
                    or slot.requirement.validation_enabled
                )
                and (
                    metadata is None
                    or metadata.text_extraction_status in (
                        TextExtraction.PENDING,
                        TextExtraction.PROCESSING,
                    )
                    or (
                        slot.requirement.validation_enabled
                        and metadata.validation_status in (
                            ValidationStatus.PENDING,
                            ValidationStatus.PROCESSING,
                        )
                    )
                )
            ),
            'can_retry_extraction': bool(
                draft
                and draft.draft_file
                and metadata
                and (
                    metadata.text_extraction_status == TextExtraction.FAILED
                    or metadata.validation_status == ValidationStatus.FAILED
                    or is_extraction_stale(metadata)
                )
            ),
        }
        row['can_submit'] = bool(
            row['is_ready'] and _submission_block_reason(row) is None
        )
        rows.append(row)
        
    return rows
 
 
def load_upload_rows(user):
    return build_rows(user, get_available_slots(user), include_history=False)


# ---------------------------------------------------------------------------
# Final submission
# ---------------------------------------------------------------------------

def _submission_block_reason(row):
    requirement = row['requirement']
    metadata = row['metadata']

    if requirement.validation_enabled:
        if metadata is None:
            return 'This document is still being prepared. Please wait for NLP processing to finish.'

        if metadata.text_extraction_status in (TextExtraction.PENDING, TextExtraction.PROCESSING):
            return 'This document is still being prepared. Please wait for NLP processing to finish.'

        if metadata.text_extraction_status != TextExtraction.COMPLETED:
            return metadata.text_extraction_error or (
                'Text extraction could not be completed. Replace the file or retry processing.'
            )

        if metadata.validation_status in (ValidationStatus.PENDING, ValidationStatus.PROCESSING):
            return 'NLP processing is still in progress. Please wait before reviewing or submitting this document.'

        if metadata.validation_status != ValidationStatus.COMPLETED:
            return metadata.validation_error or (
                'NLP processing could not be completed. Please retry processing before submitting.'
            )

        if metadata.faculty_reviewed_at is None:
            return 'Please review this document and select Mark as Reviewed before submitting.'

        return None

    if not requirement.text_extraction_enabled:
        return None

    if metadata is None:
        return 'We could not finish preparing this document. Please replace the file and try again.'

    if metadata.text_extraction_status in (TextExtraction.PENDING, TextExtraction.PROCESSING):
        return 'This document is still being prepared. Please wait a moment before submitting.'

    if metadata.text_extraction_status != TextExtraction.COMPLETED:
        return metadata.text_extraction_error or (
            'This document could not be prepared for submission. '
            'Please replace the file and try again.'
        )

    return None


def _original_filename(draft, metadata):
    if metadata and metadata.original_filename:
        return metadata.original_filename
    return Path(draft.draft_file.name).name


def _copy_draft_to_submission(draft, submission, filename, save):
    previous_name = submission.document_file.name
    try:
        with draft.draft_file.open('rb') as source:
            submission.document_file.save(filename, source, save=False)

        if save:
            submission.save(update_fields=['document_file'])
    except Exception:
        new_name = submission.document_file.name
        if new_name and new_name != previous_name:
            try:
                submission.document_file.storage.delete(new_name)
            except Exception:
                logger.exception('Could not remove an incomplete submission file %s.', new_name)
        submission.document_file.name = previous_name
        raise


def _transfer_metadata_to_submission(draft, submission, metadata=None):
    metadata = metadata or ensure_document_metadata(draft)[0]
    if not metadata:
        return

    latest_version = (
        DocumentMetadata.objects
        .filter(submission=submission)
        .aggregate(max_version=Max('version_number'))['max_version']
        or 0
    )
    metadata.draft = None
    metadata.submission = submission
    metadata.version_number = latest_version + 1
    metadata.storage_file_name = submission.document_file.name
    metadata.save(update_fields=[
        'draft', 'submission', 'version_number', 'storage_file_name', 'updated_at',
    ])


def get_next_version(submission):
    latest = submission.revisions.aggregate(latest=Max('version_number'))['latest']
    return (latest or 0) + 1


def apply_resubmission(submission, draft, original_name, metadata=None):
    DocumentRevision.objects.create(
        submission=submission,
        version_number=get_next_version(submission)
    )

    old_file_name = submission.document_file.name
    old_storage = submission.document_file.storage

    try:
        _copy_draft_to_submission(draft, submission, original_name, save=False)
        submission.status = DocumentSubmission.SubmissionStatus.RESUBMITTED
        submission.resubmitted_at = timezone.now()
        submission.save(update_fields=[
            'document_file',
            'status',
            'resubmitted_at',
        ])
        _transfer_metadata_to_submission(draft, submission, metadata)
    except Exception:
        new_file_name = submission.document_file.name
        if new_file_name and new_file_name != old_file_name:
            try:
                old_storage.delete(new_file_name)
            except Exception:
                logger.exception('Could not remove an incomplete resubmission file %s.', new_file_name)
        submission.document_file.name = old_file_name
        raise

    if old_file_name and old_file_name != submission.document_file.name:
        delete_file_after_commit(old_storage, old_file_name)


def create_submissions(user, rows):
    submissions = []

    with transaction.atomic():
        for row in rows:
            draft = row['draft']
            metadata = row['metadata']
            original_name = _original_filename(draft, metadata)

            if row['is_resubmission']:
                submission = row['submission']
                apply_resubmission(submission, draft, original_name, metadata)
            else:
                submission = DocumentSubmission.objects.create(
                    faculty=user,
                    requirement=row['requirement'],
                    slot=row['slot'],
                    status=DocumentSubmission.SubmissionStatus.SUBMITTED
                )
                try:
                    _copy_draft_to_submission(draft, submission, original_name, save=True)
                    _transfer_metadata_to_submission(draft, submission, metadata)
                except Exception:
                    if submission.document_file.name:
                        try:
                            submission.document_file.storage.delete(submission.document_file.name)
                        except Exception:
                            logger.exception('Could not remove an incomplete submission file %s.', submission.document_file.name)
                    raise

            submissions.append(submission)

            delete_file_after_commit(draft.draft_file.storage, draft.draft_file.name)
            draft.delete()

    return submissions


def _has_completed_required_submissions(faculty_member):
    counts = (
        UploadSlot.objects.active()
        .required()
        .filter(faculty=faculty_member)
        .aggregate(
            total=Count('pk'),
            incomplete=Count(
                'pk',
                filter=(
                    Q(submission__isnull=True)
                    | Q(submission__is_archived=True)
                    | Q(submission__status=DocumentSubmission.SubmissionStatus.NEEDS_REVISION)
                ),
            ),
        )
    )

    return counts['total'] > 0 and counts['incomplete'] == 0


def notify_if_faculty_completed_submissions(faculty_member, was_complete_before=False):
    if was_complete_before or not _has_completed_required_submissions(faculty_member):
        return 0

    faculty_name = faculty_member.get_full_name() or faculty_member.email
    title = 'Faculty Completed All Required Documents'
    
    message = (
        f'{faculty_name} has submitted all currently active required documents '
        'assigned to their account. The submitted records are now available in '
        'the Faculty Submissions module. Please review the uploaded documents '
        'and update their review status as appropriate.'
    )
    
    email_message = (
        'Dear iSubmit Administrator Team,\n\n'
        'This is to inform you that a faculty member has completed the submission '
        'of all currently active required documents assigned to their account.\n\n'
        f'Faculty member: {faculty_name}\n'
        f'Email address: {faculty_member.email}\n'
        'Submission status: All currently active required documents submitted\n\n'
        'The submitted records are available in the Faculty Submissions module. '
        'Please review the uploaded documents and proceed with the applicable '
        'review and approval activities.\n\n'
        'Regards,\n'
        'iSubmit Notification Service'
    )

    return notify_role_subscribers(
        notification_type=NotificationPreference.NotificationType.ALL_REQUIREMENTS_COMPLETED,
        title=title,
        message=message,
        link=reverse('admin_staff_portal:faculty_submissions_list'),
        email_subject=title,
        email_message=email_message,
    )


def _send_submission_updates(
    faculty_member,
    new_submission_count,
    resubmission_count,
    was_complete_before,
):
    try:
        refresh_management_dashboard()
        refresh_reviewer_dashboard()
        refresh_submission_pages()
        refresh_faculty_dashboard(faculty_member)
        refresh_faculty_submission_bin(faculty_member)
    except Exception:
        logger.exception('Submission realtime update failed.')

    faculty_name = faculty_member.get_full_name() or faculty_member.email
    faculty_link = reverse('admin_staff_portal:faculty_submissions_list')

    if new_submission_count:
        try:
            document_label = (
                'document' if new_submission_count == 1 else 'documents'
            )
            count_label = f'{new_submission_count} new {document_label}'
            title = 'New Document Submission'
            message = (
                f'{faculty_name} has submitted {count_label} for review. '
                'The new submission records are now available in the Faculty '
                'Submissions module. Please open the submission list to examine '
                'the uploaded files and their associated requirements.'
            )
            email_message = (
                'Dear iSubmit Administrator Team,\n\n'
                'New document submission(s) have been received through the iSubmit '
                'Faculty Portal.\n\n'
                f'Faculty member: {faculty_name}\n'
                f'Email address: {faculty_member.email}\n'
                f'New submissions: {count_label}\n\n'
                'The submission records are available in the Faculty Submissions '
                'module. Please review the uploaded files and verify that each '
                'document corresponds to its assigned requirement.\n\n'
                'Regards,\n'
                'iSubmit Notification Service'
            )
            notify_role_subscribers(
                notification_type=NotificationPreference.NotificationType.NEW_DOCUMENT_SUBMITTED,
                title=title,
                message=message,
                link=faculty_link,
                email_subject=title,
                email_message=email_message,
            )
        except Exception:
            logger.exception('Could not send new document submission notifications.')

    if resubmission_count:
        try:
            document_label = ('document' if resubmission_count == 1 else 'documents')
            count_label = f'{resubmission_count} revised {document_label}'
            title = 'Document Resubmitted'
            message = (
                f'{faculty_name} has resubmitted {count_label} following a '
                'request for revision. The updated submission records are now '
                'available in the Faculty Submissions module. Please review the '
                'latest uploaded versions and check whether the previous review '
                'remarks have been addressed.'
            )
            email_message = (
                'Dear iSubmit Administrator Team,\n\n'
                f'{faculty_name} has submitted revised documents through the '
                'iSubmit Portal.\n\n'
                f'Faculty member: {faculty_name}\n'
                f'Email address: {faculty_member.email}\n'
                f'Resubmitted files: {count_label}\n\n'
                'The updated submission records are available in the Faculty '
                'Submissions module. Please examine the latest uploaded versions '
                'and determine whether the previous review remarks have been '
                'addressed.\n\n'
                'Regards,\n'
                'iSubmit Notification Service'
            )
            notify_role_subscribers(
                notification_type=NotificationPreference.NotificationType.DOCUMENT_RESUBMITTED,
                title=title,
                message=message,
                link=faculty_link,
                email_subject=title,
                email_message=email_message,
            )
        except Exception:
            logger.exception('Could not send document resubmission notifications.')

    try:
        notify_if_faculty_completed_submissions(
            faculty_member,
            was_complete_before=was_complete_before,
        )
    except Exception:
        logger.exception('Could not send faculty completion notification.')


def process_submission(request):
    user = request.user

    slot_id = request.POST.get('slot_id', '').strip()
    if not slot_id.isdecimal():
        messages.error(request, 'The selected requirement is not available for submission.')
        return redirect(UPLOAD_PAGE)

    slots = get_available_slots(user, slot_ids={int(slot_id)})
    if not slots:
        messages.error(request, 'This requirement is no longer available for submission.')
        return redirect(UPLOAD_PAGE)

    row = build_rows(user, slots, include_history=False)[0]
    if not row['is_ready']:
        messages.error(request, 'Upload a document before submitting this requirement.')
        return redirect(UPLOAD_PAGE)

    block_reason = _submission_block_reason(row)
    if block_reason:
        messages.error(request, block_reason)
        return redirect(UPLOAD_PAGE)

    was_complete_before = _has_completed_required_submissions(user)
    new_submission_count = int(not row['is_resubmission'])
    resubmission_count = int(row['is_resubmission'])

    try:
        create_submissions(user, [row])
    except Exception:
        logger.exception('Submission failed during final processing.')
        messages.error(
            request,
            'We could not submit your documents right now. Please try again.',
        )
        
        return redirect(UPLOAD_PAGE)
 
    transaction.on_commit(
        lambda: _send_submission_updates(
            user,
            new_submission_count,
            resubmission_count,
            was_complete_before,
        )
    )
 
    messages.success(request, 'Document submitted successfully.')
    return redirect(UPLOAD_PAGE)


# ---------------------------------------------------------------------------
# Saving an uploaded draft
# ---------------------------------------------------------------------------

def save_draft_form(request, draft, success_message):
    form = DraftUploadForm(request.POST, request.FILES, instance=draft)
    if not form.is_valid():
        file_errors = form.errors.get('draft_file')
        messages.error(
            request,
            file_errors[0] if file_errors else 'Please select a valid document file.',
        )
        return redirect(UPLOAD_PAGE)

    uploaded_file = request.FILES.get('draft_file')
    old_file_name = draft.draft_file.name if draft.draft_file else ''
    old_storage = draft.draft_file.storage if draft.draft_file else None
    old_metadata = (
        DocumentMetadata.objects
        .filter(draft=draft)
        .first()
    )
    if uploaded_file and old_metadata:
        cancel_extraction(
            old_metadata.pk,
            old_metadata.text_extraction_request_id,
        )
    saved_draft = form.save()

    if not uploaded_file:
        metadata, should_enqueue = ensure_document_metadata(saved_draft)
        if should_enqueue:
            schedule_extraction(metadata)
        else:
            schedule_validation(metadata)
        messages.success(request, success_message)
        return redirect(UPLOAD_PAGE)

    metadata, should_enqueue = ensure_document_metadata(
        saved_draft, uploaded_file=uploaded_file, force_reset=True
    )

    if old_file_name and old_file_name != saved_draft.draft_file.name:
        delete_file_after_commit(old_storage, old_file_name)
    if should_enqueue:
        schedule_extraction(metadata)
    else:
        schedule_validation(metadata)

    if saved_draft.requirement.text_extraction_enabled or saved_draft.requirement.validation_enabled:
        success_message += (
            ' Text processing status will appear below; final submission will be enabled '
            'after required checks finish.'
        )
    messages.success(request, success_message)
    return redirect(UPLOAD_PAGE)
