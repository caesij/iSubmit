import hashlib
import json
import logging
import tempfile
import zipfile
from datetime import timedelta

from core.document_preview import document_preview_response
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.http import FileResponse
from django.utils.text import get_valid_filename

from django.contrib import messages
from django.db.models import Q, TextField
from django.db.models.functions import Cast
from django.shortcuts import get_object_or_404, render, redirect
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_http_methods

from accounts.decorators import access_required, access_any_required
from audits.models import AuditEvent
from audits.services import record_audit_event
from submissions.models import (
    DocumentArchiveBatch,
    DocumentMetadata,
    DocumentSubmission,
    ImportedDocumentRecord,
    SubmissionPeriod,
)
from submissions.helpers import get_submission_return_remarks
from admin_staff_portal.realtime import refresh_document_surfaces
from faculty_portal.realtime import refresh_faculty_submission_bin

from admin_staff_portal.helpers.document_repo import (
    render_document_list,
    _document_redirect,
    _selected_ids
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
    buffer = tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024, mode='w+b')
    manifest = {'format': 'isubmit-document-backup', 'version': 1, 'documents': []}
    checksums = []

    submissions = (
        DocumentSubmission.objects.filter(
            status=DocumentSubmission.SubmissionStatus.APPROVED,
            is_archived=False,
        )
        .select_related(
            'faculty', 'requirement__period', 'slot', 'reviewed_by', 'approved_by'
        )
        .prefetch_related('metadata_versions', 'revisions__reviews__reviewed_by')
        .order_by('pk')
    )

    try:
        with zipfile.ZipFile(buffer, mode='w', compression=zipfile.ZIP_DEFLATED) as archive:
            for item in submissions.iterator(chunk_size=500):
                if not item.document_file:
                    raise ValueError(f'Approved document {item.pk} does not have an attached file.')

                original_filename = item.document_file.name.rsplit('/', 1)[-1]
                archive_path = (
                    f'documents/submissions/{item.pk}/'
                    f'{get_valid_filename(original_filename)}'
                )
                digest = hashlib.sha256()

                with item.document_file.open('rb') as source:
                    with archive.open(archive_path, mode='w') as destination:
                        for chunk in source.chunks():
                            digest.update(chunk)
                            destination.write(chunk)

                checksum = digest.hexdigest()
                checksums.append(f'{checksum}  {archive_path}')
                
                manifest['documents'].append({
                    'kind': 'submission',
                    'path': archive_path,
                    'sha256': checksum,
                    'record_id': str(item.pk),
                    'original_filename': original_filename,
                    'faculty_id': str(item.faculty_id),
                    'faculty_name': item.faculty.get_full_name(),
                    'faculty_email': item.faculty.email,
                    'requirement_id': item.requirement_id,
                    'requirement_title': item.requirement.requirement_title,
                    'applies_to': item.slot.label if item.slot else None,
                    'academic_year': item.requirement.period.academic_year,
                    'semester': item.requirement.period.semester,
                    'status': item.status,
                    'initially_submitted_at': (
                        item.initially_submitted_at.isoformat()
                        if item.initially_submitted_at else None
                    ),
                    'reviewed_at': item.reviewed_at.isoformat() if item.reviewed_at else None,
                    'review_remarks': item.review_remarks,
                    'revisioned_at': item.revisioned_at.isoformat() if item.revisioned_at else None,
                    'resubmitted_at': item.resubmitted_at.isoformat() if item.resubmitted_at else None,
                    'is_pinned': item.is_pinned,
                    'reviewed_by': item.reviewed_by.get_full_name() if item.reviewed_by else None,
                    'approved_at': item.approved_at.isoformat() if item.approved_at else None,
                    'approved_by': item.approved_by.get_full_name() if item.approved_by else None,
                    'is_archived': item.is_archived,
                    'archived_at': item.archived_at.isoformat() if item.archived_at else None,
                    'metadata_versions': [
                        {
                            'version_number': metadata.version_number,
                            'original_filename': metadata.original_filename,
                            'content_type': metadata.content_type,
                            'file_size': metadata.file_size,
                            'page_count': metadata.page_count,
                            'text_extraction_status': metadata.text_extraction_status,
                            'extracted_text': metadata.extracted_text,
                            'text_extraction_error': metadata.text_extraction_error,
                            'validation_status': metadata.validation_status,
                            'validation_result': metadata.validation_result,
                            'validation_error': metadata.validation_error,
                            'faculty_reviewed_at': (
                                metadata.faculty_reviewed_at.isoformat()
                                if metadata.faculty_reviewed_at else None
                            ),
                        }
                        for metadata in item.metadata_versions.all()
                    ],
                    'revisions': [
                        {
                            'version_number': revision.version_number,
                            'uploaded_at': revision.uploaded_at.isoformat(),
                            'reviews': [
                                {
                                    'reviewer': review.reviewed_by.get_full_name()
                                    if review.reviewed_by else None,
                                    'remarks': review.remarks,
                                    'reviewed_at': review.reviewed_at.isoformat()
                                    if review.reviewed_at else None,
                                }
                                for review in revision.reviews.all()
                            ],
                        }
                        for revision in item.revisions.all()
                    ],
                })

            archive.writestr(
                'manifest.json',
                json.dumps(manifest, ensure_ascii=False, indent=2),
            )
            
            archive.writestr('checksums.sha256', '\n'.join(checksums) + ('\n' if checksums else ''))

        buffer.seek(0)
        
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
                    f'{len(manifest["documents"])} approved Repository document(s).'
                ),
                request=request,
                metadata={'count': len(manifest['documents'])},
            )     
        except Exception:
            logger.exception('Could not record the document-backup export audit event.')
        return response
    
    except Exception:
        buffer.close()
        logger.exception('Unable to create the approved-document backup archive.')
        messages.error(
            request,
            'The document backup could not be completed. No partial backup was downloaded.',
        )
        
        return redirect('admin_staff_portal:document_repo')


@access_required('access_document_repository', 'manage_document_archive')
@require_http_methods(['POST'])
def import_document_backup_view(request):
    upload = request.FILES.get('backup_file')
    repository_url = reverse('admin_staff_portal:document_repo')

    def summary_redirect(imported_count, skipped_count, failed_count):
        return redirect(
            f'{repository_url}?imported={imported_count}'
            f'&skipped={skipped_count}&failed={failed_count}'
        )

    if (
        not upload
        or not upload.name.lower().endswith('.zip')
        or upload.size > 500 * 1024 * 1024
    ):
        return summary_redirect(0, 0, 1)

    imported = 0
    skipped = 0
    failed = 0
    batch = None
    verified_records = []

    try:
        with zipfile.ZipFile(upload) as package:
            members = package.infolist()
            member_names = [member.filename for member in members]
            if sum(member.file_size for member in members) > 1024 * 1024 * 1024:
                raise ValueError('The uncompressed backup exceeds the 1 GB import limit.')
            if (
                len(members) > 10000
                or len(member_names) != len(set(member_names))
                or any(
                    name.startswith('/') or '..' in name.split('/')
                    for name in member_names
                )
            ):
                raise ValueError('The archive contains unsafe paths or too many entries.')

            manifest_info = package.getinfo('manifest.json')
            checksum_info = package.getinfo('checksums.sha256')
            if manifest_info.file_size > 25 * 1024 * 1024 or checksum_info.file_size > 2 * 1024 * 1024:
                raise ValueError('The backup manifest or checksum list is too large.')
            manifest = json.loads(package.read(manifest_info))
            if (
                manifest.get('format') != 'isubmit-document-backup'
                or manifest.get('version') != 1
            ):
                raise ValueError('Unsupported backup format.')

            records = manifest.get('documents', [])
            if not isinstance(records, list) or len(records) > 10000:
                raise ValueError('The backup manifest contains an invalid number of records.')

            expected_checksums = {}
            checksum_text = package.read(checksum_info).decode('utf-8')
            for line in checksum_text.splitlines():
                if not line:
                    continue
                digest, path = line.split('  ', 1)
                expected_checksums[path] = digest

            approved_records = []
            for record in records:
                if not isinstance(record, dict):
                    skipped += 1
                    continue
                if (
                    record.get('kind') != 'submission'
                    or record.get('status') != DocumentSubmission.SubmissionStatus.APPROVED
                    or record.get('is_archived') is True
                ):
                    skipped += 1
                    continue
                approved_records.append(record)

            for record in approved_records:
                path = record.get('path')
                if not isinstance(path, str) or not path or path not in member_names:
                    raise ValueError('A document entry references a missing archive file.')
                member = package.getinfo(path)
                if member.is_dir() or member.file_size > 50 * 1024 * 1024:
                    raise ValueError('A document is a directory entry or exceeds the 50 MB per-file limit.')

                digest = hashlib.sha256()
                with package.open(member, 'r') as source:
                    while True:
                        chunk = source.read(1024 * 1024)
                        if not chunk:
                            break
                        digest.update(chunk)
                actual_digest = digest.hexdigest()
                if (
                    expected_checksums.get(path) != actual_digest
                    or record.get('sha256') != actual_digest
                ):
                    raise ValueError('A document checksum did not match.')

                faculty_email = str(record.get('faculty_email') or '').strip().casefold()
                faculty_id = str(record.get('faculty_id') or '').strip()
                faculty_name = str(record.get('faculty_name') or '').strip().casefold()
                requirement_title = str(record.get('requirement_title') or '').strip()
                academic_year = str(record.get('academic_year') or '').strip()
                semester = str(record.get('semester') or '').strip()
                if not (faculty_email or faculty_id or faculty_name):
                    raise ValueError('A document is missing its faculty identity.')
                if not (requirement_title and academic_year and semester):
                    raise ValueError('A document is missing its requirement or academic-period details.')

                legacy_faculty_key = faculty_email or faculty_id or faculty_name
                faculty_identity = (
                    f'email:{faculty_email}' if faculty_email
                    else f'id:{faculty_id}' if faculty_id
                    else f'name:{faculty_name}'
                )

                faculty_key = hashlib.sha256(faculty_identity.encode('utf-8')).hexdigest()
                requirement_key = requirement_title.casefold()
                verified_records.append({
                    'record': record,
                    'digest': actual_digest,
                    'faculty_email': faculty_email,
                    'faculty_id': faculty_id,
                    'faculty_name': faculty_name,
                    'faculty_key': faculty_key,
                    'legacy_faculty_key': legacy_faculty_key,
                    'requirement_title': requirement_title,
                    'requirement_key': requirement_key,
                    'academic_year': academic_year,
                    'semester': semester,
                })

        upload.seek(0)
        package_digest = hashlib.sha256()
        while True:
            chunk = upload.read(1024 * 1024)
            if not chunk:
                break
            package_digest.update(chunk)
        package_hash = package_digest.hexdigest()

        if DocumentArchiveBatch.objects.filter(package_sha256=package_hash).exists():
            skipped += len(verified_records)
            verified_records = []

        if verified_records:
            batch = DocumentArchiveBatch.objects.create(
                uploaded_by=request.user,
                source_filename=upload.name[:255],
                record_count=0,
                checksum_verified=True,
                package_sha256=package_hash,
            )

            upload.seek(0)
            with zipfile.ZipFile(upload) as package:
                for item in verified_records:
                    record = item['record']
                    faculty_key = item['faculty_key']
                    requirement_key = item['requirement_key']
                    academic_year = item['academic_year']
                    semester = item['semester']
                    digest = item['digest']

                    duplicate = ImportedDocumentRecord.objects.filter(
                        content_sha256=digest,
                        faculty_key__in=(faculty_key, item['legacy_faculty_key']),
                        requirement_key=requirement_key,
                        academic_year=academic_year,
                        semester=semester,
                    ).exists()

                    candidates = DocumentSubmission.objects.filter(
                        status=DocumentSubmission.SubmissionStatus.APPROVED,
                        requirement__requirement_title__iexact=item['requirement_title'],
                        requirement__period__academic_year=academic_year,
                        requirement__period__semester=semester,
                    ).select_related('faculty')

                    if item['faculty_email']:
                        candidates = candidates.filter(
                            faculty__email__iexact=item['faculty_email']
                        )
                    elif item['faculty_id']:
                        candidates = candidates.filter(faculty_id=item['faculty_id'])

                    comparison_failed = False
                    if not duplicate:
                        for candidate in candidates.iterator(chunk_size=200):
                            if (
                                not item['faculty_email']
                                and not item['faculty_id']
                                and candidate.faculty.get_full_name().strip().casefold()
                                != item['faculty_name']
                            ):
                                continue
                            if not candidate.document_file:
                                comparison_failed = True
                                logger.error(
                                    'Approved document %s has no file to compare during backup import.',
                                    candidate.pk,
                                )
                                break
                            try:
                                existing_digest = hashlib.sha256()
                                with candidate.document_file.open('rb') as existing_file:
                                    for chunk in existing_file.chunks():
                                        existing_digest.update(chunk)
                                if existing_digest.hexdigest() == digest:
                                    duplicate = True
                                    break
                            except Exception:
                                logger.exception(
                                    'Unable to compare approved document %s during backup import.',
                                    candidate.pk,
                                )
                                comparison_failed = True
                                break

                    if comparison_failed:
                        failed += 1
                        continue

                    if duplicate:
                        skipped += 1
                        continue

                    original_filename = (
                        record.get('original_filename')
                        or record['path'].rsplit('/', 1)[-1]
                    )
                    stored_file = None
                    try:
                        data = package.read(record['path'])
                        imported_record = ImportedDocumentRecord(
                            batch=batch,
                            original_filename=original_filename[:512],
                            snapshot=record,
                            source_record_id=str(record.get('record_id', ''))[:64],
                            content_sha256=digest,
                            faculty_key=faculty_key,
                            requirement_key=requirement_key,
                            academic_year=academic_year,
                            semester=semester,
                        )
                        with transaction.atomic():
                            imported_record.original_file.save(
                                get_valid_filename(original_filename),
                                ContentFile(data),
                                save=False,
                            )
                            stored_file = imported_record.original_file.name
                            imported_record.save()
                        imported += 1
                    except IntegrityError:
                        if stored_file:
                            try:
                                imported_record.original_file.storage.delete(stored_file)
                            except Exception:
                                logger.exception('Could not remove an incomplete imported file.')
                        skipped += 1
                    except Exception:
                        if stored_file:
                            try:
                                imported_record.original_file.storage.delete(stored_file)
                            except Exception:
                                logger.exception('Could not remove an incomplete imported file.')
                        logger.exception(
                            'Unable to import approved document %s.',
                            record.get('record_id'),
                        )
                        failed += 1

            batch.record_count = imported
            batch.save(update_fields=['record_count'])
            if imported == 0:
                batch.delete()
                batch = None

    except Exception:
        logger.exception('Document backup import failed.')
        if batch and batch.pk:
            batch.record_count = imported
            batch.save(update_fields=['record_count'])
            if imported == 0:
                batch.delete()
                batch = None
        failed += 1

    if batch or imported or skipped or failed:
        try:
            record_audit_event(
                action=AuditEvent.Action.DOCUMENT_BACKUP_IMPORT,
                description=(
                    f'Imported {imported} approved document record(s) from {upload.name}; '
                    f'skipped {skipped}; failed {failed}.'
                ),
                request=request,
                metadata={
                    'batch_id': batch.pk if batch else None,
                    'imported': imported,
                    'skipped': skipped,
                    'failed': failed,
                },
            )
        except Exception:
            logger.exception('Could not record the document-backup import audit event.')

    return summary_redirect(imported, skipped, failed)


@access_required('access_document_repository', 'manage_document_archive')
@require_http_methods(['GET'])
def imported_document_archive_view(request):
    records = ImportedDocumentRecord.objects.select_related('batch', 'batch__uploaded_by').all()

    search_query = request.GET.get('q', '').strip()
    academic_year_filter = request.GET.get('academic_year', '').strip()
    semester_filter = request.GET.get('semester', '').strip()
    batch_filter = request.GET.get('batch', '').strip()

    if search_query:
        records = records.annotate(
            snapshot_search_text=Cast('snapshot', output_field=TextField())
        ).filter(
            Q(original_filename__icontains=search_query)
            | Q(snapshot_search_text__icontains=search_query)
            | Q(batch__source_filename__icontains=search_query)
        )

    if academic_year_filter:
        records = records.filter(academic_year=academic_year_filter)

    if semester_filter:
        records = records.filter(semester=semester_filter)

    if batch_filter.isdigit():
        records = records.filter(batch_id=int(batch_filter))

    records = records.order_by('-created_at', '-pk')
    result_count = records.count()

    page_obj = Paginator(records, 25).get_page(request.GET.get('page'))

    query_params = request.GET.copy()
    query_params.pop('page', None)
    query_params.pop('status', None)

    context = {
        'records': page_obj.object_list,
        'page_obj': page_obj,
        'search_query': search_query,
        'selected_academic_year': academic_year_filter,
        'selected_semester': semester_filter,
        'selected_batch': batch_filter,
        'academic_years': ImportedDocumentRecord.objects.exclude(
            academic_year=''
        ).values_list(
            'academic_year', flat=True
        ).distinct().order_by('-academic_year'),
        'semester_choices': SubmissionPeriod.Semester.choices,
        'batches': DocumentArchiveBatch.objects.order_by(
            '-imported_at'
        ).only(
            'pk', 'source_filename', 'imported_at'
        ),
        'result_count': result_count,
        'total_count': ImportedDocumentRecord.objects.count(),
        'query_string': query_params.urlencode(),
    }

    return render(request, f'{TEMPLATE_DIR}/imported_backups.html', context)


@access_required('access_document_repository', 'manage_document_archive')
@require_http_methods(['GET'])
def imported_document_file_view(request, record_id):
    record = get_object_or_404(
        ImportedDocumentRecord.objects.select_related('batch', 'batch__uploaded_by'),
        pk=record_id,
    )
    if request.GET.get('preview') == '1':
        return document_preview_response(request, record.original_file)

    snapshot = record.snapshot if isinstance(record.snapshot, dict) else {}
    metadata_versions = [
        item for item in (snapshot.get('metadata_versions') or [])
        if isinstance(item, dict)
    ]
    latest_metadata = max(
        metadata_versions,
        key=lambda item: item.get('version_number', 0),
        default={},
    )

    def parsed_date(name):
        value = snapshot.get(name)
        return parse_datetime(value) if isinstance(value, str) else None

    context = {
        'record': record,
        'snapshot': snapshot,
        'latest_metadata': latest_metadata,
        'revisions': [item for item in (snapshot.get('revisions') or []) if isinstance(item, dict)],
        'submitted_at': parsed_date('initially_submitted_at'),
        'reviewed_at': parsed_date('reviewed_at'),
        'approved_at': parsed_date('approved_at'),
        'revisioned_at': parsed_date('revisioned_at'),
        'resubmitted_at': parsed_date('resubmitted_at'),
        'back_url_name': 'admin_staff_portal:imported_document_archive',
    }
    
    return render(request, f'{TEMPLATE_DIR}/imported_document_file_view.html', context)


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
