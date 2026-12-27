import logging
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from django.db.models import Q

from core.document_preview import document_preview_response
from accounts.decorators import access_any_required, access_required
from audits.models import AuditEvent
from audits.services import record_audit_event
from submissions.helpers import get_submission_return_remarks
from admin_staff_portal.realtime import refresh_document_surfaces
from faculty_portal.realtime import refresh_faculty_submission_bin
from submissions.models import (
    DocumentMetadata,
    DocumentSubmission,
    ImportedDocumentRecord,
)
from admin_staff_portal.helpers.document_repo import (
    _document_redirect,
    _selected_ids,
    get_imported_document_archive_context,
    get_imported_document_file_context,
    render_document_list,
)
from admin_staff_portal.helpers.document_repo_backup import (
    BackupLimitExceeded,
    create_document_backup_archive,
    import_document_backup,
)

logger = logging.getLogger(__name__)

TEMPLATE_DIR = 'admin_staff_portal/core/documents'

User = get_user_model()


@access_required('access_document_repository')
@require_http_methods(['GET'])
def document_repo_view(request):
    return render_document_list(request, template_name=f'{TEMPLATE_DIR}/document_repo.html')


@access_required('access_document_archive')
@require_http_methods(['GET'])
def document_archive_view(request):
    return render_document_list(
        request,
        template_name=f'{TEMPLATE_DIR}/document_archive.html',
        archived=True
    )


@access_required('access_document_repository', 'manage_document_archive')
@require_http_methods(['POST'])
def bulk_archive_document_view(request):
    document_ids = _selected_ids(request)
    if not document_ids:
        messages.warning(request, 'Select at least one document to archive.')
        return _document_redirect(False)

    now = timezone.now()
    
    documents = DocumentSubmission.objects.filter(
        id__in=document_ids,
        status=DocumentSubmission.SubmissionStatus.APPROVED,
        is_archived=False,
    )
    
    faculty_ids = list(documents.values_list('faculty_id', flat=True))
    
    updated = documents.update(
        is_archived=True,
        archived_at=now,
        archive_expires_at=now + timedelta(days=30),
    )
    if updated:
        record_audit_event(
            action=AuditEvent.Action.DOCUMENT_ARCHIVE,
            description=f'Archived {updated} approved document(s).',
            request=request,
            target_type='submissions.DocumentSubmission',
            target_label=f'{updated} document(s)',
            metadata={'count': updated},
        )

    refresh_document_surfaces(faculty_ids)
    messages.success(request, f'{updated} document(s) archived.')
    
    return _document_redirect(False)


@access_required('access_document_archive', 'manage_document_archive')
@require_http_methods(['POST'])
def bulk_restore_document_view(request):
    document_ids = _selected_ids(request)
    if not document_ids:
        messages.warning(request, 'Select at least one document to restore.')
        return _document_redirect(True)

    documents = DocumentSubmission.objects.filter(
        id__in=document_ids,
        status=DocumentSubmission.SubmissionStatus.APPROVED,
        is_archived=True,
        archive_expires_at__gt=timezone.now(),
    )
    
    faculty_ids = list(documents.values_list('faculty_id', flat=True))
    
    updated = documents.update(
        is_archived=False,
        archived_at=None,
        archive_expires_at=None,
    )
    if updated:
        record_audit_event(
            action=AuditEvent.Action.DOCUMENT_RESTORE,
            description=f'Restored {updated} archived document(s).',
            request=request,
            target_type='submissions.DocumentSubmission',
            target_label=f'{updated} document(s)',
            metadata={'count': updated},
        )

    refresh_document_surfaces(faculty_ids)
    messages.success(request, f'{updated} document(s) restored.')
    
    return _document_redirect(True)


@access_required('access_document_archive', 'manage_document_archive')
@require_http_methods(['POST'])
def bulk_permanently_delete_document_view(request):
    document_ids = _selected_ids(request)
    if not document_ids:
        messages.warning(request, 'Select at least one document to delete.')
        return _document_redirect(True)

    storage = DocumentSubmission._meta.get_field('document_file').storage

    with transaction.atomic():
        documents = list(
            DocumentSubmission.objects.select_for_update()
            .filter(
                id__in=document_ids,
                status=DocumentSubmission.SubmissionStatus.APPROVED,
                is_archived=True,
            )
            .values_list('id', 'faculty_id', 'document_file')
        )

        selected_ids = [document_id for document_id, _faculty_id, _file_name in documents]
        faculty_ids = {faculty_id for _document_id, faculty_id, _file_name in documents}
        file_names = {
            file_name
            for _document_id, _faculty_id, file_name in documents
            if file_name
        }
        deleted_count = len(documents)

        if deleted_count:
            record_audit_event(
                action=AuditEvent.Action.DOCUMENT_DELETE,
                description=f'Permanently deleted {deleted_count} archived document(s).',
                request=request,
                target_type='submissions.DocumentSubmission',
                target_label=f'{deleted_count} document(s)',
                metadata={'count': deleted_count},
            )
            DocumentSubmission.objects.filter(pk__in=selected_ids).delete()

    failed_file_count = 0
    for file_name in file_names:
        try:
            storage.delete(file_name)
        except Exception:
            failed_file_count += 1
            logger.exception(
                'Could not delete cloud file %s after its document record was removed.',
                file_name,
            )

    try:
        for faculty in User.objects.filter(pk__in=faculty_ids).only('pk').iterator():
            refresh_faculty_submission_bin(faculty)
    except Exception:
        logger.exception('Could not refresh faculty submission bins after document deletion.')

    try:
        refresh_document_surfaces(faculty_ids)
    except Exception:
        logger.exception('Could not refresh document surfaces after permanent deletion.')

    if failed_file_count:
        messages.warning(
            request,
            f'{deleted_count} document(s) were permanently deleted, but '
            f'{failed_file_count} cloud file(s) could not be removed. '
            'Please contact the system administrator for cleanup.',
        )
    else:
        messages.success(request, f'{deleted_count} document(s) permanently deleted.')

    return _document_redirect(True)


@access_required('access_document_repository', 'manage_document_archive')
@require_http_methods(['POST'])
def archive_document_view(request, document_id):
    request.POST = request.POST.copy()
    request.POST.setlist('document_ids', [str(document_id)])
    return bulk_archive_document_view(request)


@access_required('access_document_archive', 'manage_document_archive')
@require_http_methods(['POST'])
def restore_document_view(request, document_id):
    request.POST = request.POST.copy()
    request.POST.setlist('document_ids', [str(document_id)])
    return bulk_restore_document_view(request)


@access_required('access_document_archive', 'manage_document_archive')
@require_http_methods(['POST'])
def permanently_delete_document_view(request, document_id):
    request.POST = request.POST.copy()
    request.POST.setlist('document_ids', [str(document_id)])
    return bulk_permanently_delete_document_view(request)


@access_any_required('access_document_repository', 'access_document_archive')
@require_http_methods(['GET'])
def document_file_view(request, document_id):
    visibility = Q(pk__in=[])
    if request.user.has_perm('accounts.access_document_repository'):
        visibility |= Q(is_archived=False)
    if request.user.has_perm('accounts.access_document_archive'):
        visibility |= Q(is_archived=True)

    document = get_object_or_404(
        DocumentSubmission.objects.select_related(
            'requirement__period',
            'faculty',
            'faculty__faculty_profile',
            'slot__program',
            'slot__course',
            'reviewed_by',
            'approved_by',
        ).filter(visibility).prefetch_related('revisions__reviews__reviewed_by'),
        pk=document_id,
        status=DocumentSubmission.SubmissionStatus.APPROVED,
    )

    if request.GET.get('preview') == '1':
        return document_preview_response(request, document.document_file)

    back_url_name = (
        'admin_staff_portal:document_archive'
        if document.is_archived and request.user.has_perm('accounts.access_document_archive')
        else 'admin_staff_portal:document_repo'
    )
    context = {
        'document': document,
        'metadata': DocumentMetadata.objects.filter(
            submission=document
        ).order_by('-version_number').first(),
        'back_url_name': back_url_name,
        'return_remarks': get_submission_return_remarks(document),
    }

    return render(request, f'{TEMPLATE_DIR}/document_file_view.html', context)


@access_required('access_document_repository', 'manage_document_archive')
@require_http_methods(['GET'])
def export_document_backup_view(request):
    try:
        buffer, document_count = create_document_backup_archive()
    except BackupLimitExceeded as exc:
        logger.warning('Document backup export stopped: %s', exc)
        messages.error(request, str(exc))
        return redirect('admin_staff_portal:document_repo')
    except Exception:
        logger.exception('Unable to create the document backup archive.')
        messages.error(
            request,
            'The document backup could not be completed. '
            'No partial backup was downloaded.',
        )
        return redirect('admin_staff_portal:document_repo')

    response = FileResponse(
        buffer,
        as_attachment=True,
        filename='isubmit-document-backup.zip',
        content_type='application/zip',
    )
    response['Cache-Control'] = 'no-store'

    try:
        record_audit_event(
            action=AuditEvent.Action.DOCUMENT_BACKUP_EXPORT,
            description=(
                'Exported backup containing '
                f'{document_count} non-draft document submission(s).'
            ),
            request=request,
            metadata={'count': document_count},
        )
    except Exception:
        logger.exception(
            'Could not record the document-backup export audit event.'
        )

    return response


@access_required('access_document_repository', 'manage_document_archive')
@require_http_methods(['POST'])
def import_document_backup_view(request):
    repository_url = reverse('admin_staff_portal:document_repo')
    upload = request.FILES.get('backup_file')
    source_filename = getattr(upload, 'name', '') or 'unknown backup'

    result = import_document_backup(upload, request.user)
    imported = result['imported']
    recovered = result['recovered']
    skipped = result['skipped']
    failed = result['failed']
    batch = result['batch']

    if batch or imported or recovered or skipped or failed:
        try:
            record_audit_event(
                action=AuditEvent.Action.DOCUMENT_BACKUP_IMPORT,
                description=(
                    f'Imported {imported} historical document snapshot(s) '
                    f'from {source_filename}; recovered {recovered}; '
                    f'skipped {skipped}; failed {failed}.'
                ),
                request=request,
                metadata={
                    'batch_id': batch.pk if batch else None,
                    'manifest_version': result['manifest_version'],
                    'package_sha256': result['package_sha256'],
                    'imported': imported,
                    'recovered': recovered,
                    'skipped': skipped,
                    'failed': failed,
                },
            )
        except Exception:
            logger.exception(
                'Could not record the document-backup import audit event.'
            )

    return redirect(
        f'{repository_url}?imported={imported}'
        f'&recovered={recovered}&skipped={skipped}&failed={failed}'
    )


@access_required('access_document_repository', 'manage_document_archive')
@require_http_methods(['GET'])
def imported_document_archive_view(request):
    context = get_imported_document_archive_context(request)
    return render(
        request,
        f'{TEMPLATE_DIR}/imported_backups.html',
        context,
    )


@access_required('access_document_repository', 'manage_document_archive')
@require_http_methods(['GET'])
def imported_document_file_view(request, record_id):
    record = get_object_or_404(
        ImportedDocumentRecord.objects.select_related(
            'batch',
            'batch__uploaded_by',
        ),
        pk=record_id,
    )

    if request.GET.get('preview') == '1':
        return document_preview_response(request, record.original_file)

    context = get_imported_document_file_context(record)
    return render(
        request,
        f'{TEMPLATE_DIR}/imported_document_file_view.html',
        context,
    )


@access_required('access_document_repository', 'manage_document_archive')
@require_http_methods(['GET'])
def imported_document_download_view(request, record_id):
    record = get_object_or_404(ImportedDocumentRecord, pk=record_id)
    
    response = FileResponse(
        record.original_file.open('rb'),
        as_attachment=True,
        filename=record.original_filename,
    )
    
    response['Cache-Control'] = 'private, no-store'
    
    return response
