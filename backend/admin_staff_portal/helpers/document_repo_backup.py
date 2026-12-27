import hashlib
import json
import logging
import tempfile
import uuid
import zipfile

from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.text import get_valid_filename

from admin_staff_portal.helpers.document_repo import (
    _build_document_backup_snapshot,
    _document_snapshot_fingerprint,
)
from submissions.models import (
    DocumentArchiveBatch,
    DocumentSubmission,
    ImportedDocumentRecord,
)


logger = logging.getLogger(__name__)

MAX_BACKUP_COMPRESSED_BYTES = 500 * 1024 * 1024
MAX_BACKUP_UNCOMPRESSED_BYTES = 1024 * 1024 * 1024
MAX_BACKUP_DOCUMENT_BYTES = 50 * 1024 * 1024
MAX_BACKUP_ENTRIES = 10_000
MAX_BACKUP_DOCUMENTS = MAX_BACKUP_ENTRIES - 2
MAX_BACKUP_MANIFEST_BYTES = 25 * 1024 * 1024
MAX_BACKUP_CHECKSUMS_BYTES = 2 * 1024 * 1024


class BackupLimitExceeded(Exception):
    """Raised when a backup exceeds the shared import/export safety limits."""


class BackupStorageUnavailable(Exception):
    """Raised when storage cannot be checked safely during recovery."""


def _sha256_stream(source):
    digest = hashlib.sha256()

    if hasattr(source, 'chunks'):
        chunks = source.chunks()
    else:
        def read_chunks():
            while True:
                chunk = source.read(1024 * 1024)
                if not chunk:
                    break
                yield chunk

        chunks = read_chunks()

    for chunk in chunks:
        digest.update(chunk)

    return digest.hexdigest()


def _is_storage_not_found_error(exc):
    if isinstance(exc, FileNotFoundError):
        return True

    response = getattr(exc, 'response', None)
    if not isinstance(response, dict):
        return False

    error = response.get('Error', {})
    code = str(error.get('Code', '')).casefold()
    return code in {'404', 'nosuchkey', 'notfound', 'nosuchobject'}


def _read_stored_file_sha256(file_field):
    if not file_field or not file_field.name:
        return 'missing', None

    storage = file_field.storage
    file_name = file_field.name

    try:
        if not storage.exists(file_name):
            return 'missing', None

        with file_field.open('rb') as source:
            return 'available', _sha256_stream(source)

    except Exception as exc:
        if _is_storage_not_found_error(exc):
            return 'missing', None

        logger.exception(
            'Could not read stored document file %s.',
            file_name,
        )
        return 'unavailable', None


def _stored_file_integrity(file_field, expected_sha256):
    state, actual_digest = _read_stored_file_sha256(file_field)

    if state != 'available':
        return state, None

    if actual_digest == expected_sha256:
        return 'intact', actual_digest

    return 'corrupt', actual_digest


def _restore_imported_document_file(record, file_data, expected_sha256):
    if hashlib.sha256(file_data).hexdigest() != expected_sha256:
        raise ValueError('The recovery file does not match its verified checksum.')

    storage = record.original_file.storage
    old_file_name = None
    new_file_name = None

    try:
        with transaction.atomic():
            locked_record = ImportedDocumentRecord.objects.select_for_update().get(
                pk=record.pk
            )

            state, _actual_digest = _stored_file_integrity(
                locked_record.original_file,
                expected_sha256,
            )

            if state == 'intact':
                if locked_record.content_sha256 != expected_sha256:
                    locked_record.content_sha256 = expected_sha256
                    locked_record.save(update_fields=['content_sha256'])
                return False

            if state == 'unavailable':
                raise BackupStorageUnavailable(
                    'The existing imported file could not be checked because '
                    'the configured storage is unavailable.'
                )

            old_file_name = locked_record.original_file.name
            safe_filename = (
                get_valid_filename(locked_record.original_filename)
                or 'document'
            )
            recovery_path = (
                'imported-document-archives/recovered/'
                f'{locked_record.pk}/{uuid.uuid4().hex}/{safe_filename}'
            )

            new_file_name = storage.save(
                recovery_path,
                ContentFile(file_data),
            )

            locked_record.original_file.name = new_file_name
            locked_record.content_sha256 = expected_sha256
            locked_record.save(
                update_fields=['original_file', 'content_sha256']
            )

    except Exception:
        if new_file_name:
            try:
                storage.delete(new_file_name)
            except Exception:
                logger.exception(
                    'Could not remove an uncommitted recovery file %s.',
                    new_file_name,
                )
        raise

    if old_file_name and old_file_name != new_file_name:
        try:
            storage.delete(old_file_name)
        except Exception:
            logger.exception(
                'The imported document was restored, but the old file %s '
                'could not be removed.',
                old_file_name,
            )

    logger.warning(
        'Restored missing or checksum-mismatched imported document record %s.',
        record.pk,
    )
    return True


def create_document_backup_archive():
    exported_at = timezone.now()
    buffer = tempfile.SpooledTemporaryFile(
        max_size=8 * 1024 * 1024,
        mode='w+b',
    )

    manifest = {
        'format': 'isubmit-document-backup',
        'version': 2,
        'documents': [],
    }
    checksums = []

    submissions = (
        DocumentSubmission.objects.filter(
            status__in=DocumentSubmission.SubmissionStatus.values,
        )
        .select_related(
            'faculty',
            'requirement__period',
            'slot__course',
            'slot__program',
            'reviewed_by',
            'approved_by',
        )
        .prefetch_related(
            'metadata_versions',
            'revisions__reviews__reviewed_by',
        )
        .order_by('pk')
    )

    try:
        if submissions.count() > MAX_BACKUP_DOCUMENTS:
            raise BackupLimitExceeded(
                f'The backup can contain at most {MAX_BACKUP_DOCUMENTS:,} documents.'
            )

        total_document_bytes = 0

        with zipfile.ZipFile(
            buffer,
            mode='w',
            compression=zipfile.ZIP_DEFLATED,
        ) as archive:
            for document_number, item in enumerate(
                submissions.iterator(chunk_size=500),
                start=1,
            ):
                if document_number > MAX_BACKUP_DOCUMENTS:
                    raise BackupLimitExceeded(
                        f'The backup can contain at most {MAX_BACKUP_DOCUMENTS:,} documents.'
                    )

                if not item.document_file:
                    raise ValueError(
                        f'Document submission {item.pk} has no attached file.'
                    )

                original_filename = item.document_file.name.rsplit('/', 1)[-1]
                archive_path = (
                    f'documents/submissions/{item.pk}/'
                    f'{get_valid_filename(original_filename)}'
                )

                digest = hashlib.sha256()
                document_size = 0

                with item.document_file.open('rb') as source:
                    with archive.open(archive_path, mode='w') as destination:
                        for chunk in source.chunks():
                            chunk_size = len(chunk)

                            if document_size + chunk_size > MAX_BACKUP_DOCUMENT_BYTES:
                                raise BackupLimitExceeded(
                                    f'The document "{original_filename}" exceeds '
                                    'the 50 MB per-document backup limit.'
                                )

                            if (
                                total_document_bytes + chunk_size
                                > MAX_BACKUP_UNCOMPRESSED_BYTES
                            ):
                                raise BackupLimitExceeded(
                                    'The backup exceeds the 1 GB uncompressed limit.'
                                )

                            document_size += chunk_size
                            total_document_bytes += chunk_size
                            digest.update(chunk)
                            destination.write(chunk)

                if buffer.tell() > MAX_BACKUP_COMPRESSED_BYTES:
                    raise BackupLimitExceeded(
                        'The compressed backup exceeds the 500 MB limit.'
                    )

                checksum = digest.hexdigest()
                checksums.append(f'{checksum}  {archive_path}')
                manifest['documents'].append(
                    _build_document_backup_snapshot(
                        item,
                        archive_path,
                        checksum,
                        exported_at=exported_at,
                    )
                )

            manifest_data = json.dumps(
                manifest,
                ensure_ascii=False,
                indent=2,
            ).encode('utf-8')
            checksums_data = (
                '\n'.join(checksums) + ('\n' if checksums else '')
            ).encode('utf-8')

            if len(manifest_data) > MAX_BACKUP_MANIFEST_BYTES:
                raise BackupLimitExceeded(
                    'The backup manifest exceeds the 25 MB limit.'
                )

            if len(checksums_data) > MAX_BACKUP_CHECKSUMS_BYTES:
                raise BackupLimitExceeded(
                    'The backup checksum list exceeds the 2 MB limit.'
                )

            if (
                total_document_bytes + len(manifest_data) + len(checksums_data)
                > MAX_BACKUP_UNCOMPRESSED_BYTES
            ):
                raise BackupLimitExceeded(
                    'The backup exceeds the 1 GB uncompressed limit.'
                )

            archive.writestr('manifest.json', manifest_data)
            archive.writestr('checksums.sha256', checksums_data)

        if buffer.tell() > MAX_BACKUP_COMPRESSED_BYTES:
            raise BackupLimitExceeded(
                'The compressed backup exceeds the 500 MB limit.'
            )

        buffer.seek(0)
        return buffer, len(manifest['documents'])

    except Exception:
        buffer.close()
        raise


def _live_submission_matches_snapshot(item, expected_digest, snapshot_hash):
    if not item['faculty_email'] and not item['faculty_name']:
        return False

    candidates = DocumentSubmission.objects.filter(
        requirement__requirement_title__iexact=item['requirement_title'],
        requirement__period__academic_year=item['academic_year'],
        requirement__period__semester=item['semester'],
    ).select_related(
        'faculty',
        'requirement__period',
        'slot__course',
        'slot__program',
        'reviewed_by',
        'approved_by',
    ).prefetch_related(
        'metadata_versions',
        'revisions__reviews__reviewed_by',
    )

    if item['faculty_email']:
        candidates = candidates.filter(
            faculty__email__iexact=item['faculty_email']
        )

    for candidate in candidates.iterator(chunk_size=100):
        if (
            not item['faculty_email']
            and candidate.faculty.get_full_name().strip().casefold()
            != item['faculty_name']
        ):
            continue

        state, current_digest = _read_stored_file_sha256(
            candidate.document_file
        )

        if state != 'available':
            logger.warning(
                'Could not compare live submission %s (%s); preserving the '
                'verified backup as a separate historical snapshot.',
                candidate.pk,
                state,
            )
            continue

        if current_digest != expected_digest:
            # The current live file may simply be a later version. Do not
            # overwrite it or label it corrupted; preserve the backup separately.
            continue

        current_snapshot = _build_document_backup_snapshot(
            candidate,
            archive_path=None,
            checksum=current_digest,
        )

        if (
            _document_snapshot_fingerprint(current_snapshot)
            == snapshot_hash
        ):
            return True

    return False


def _import_verified_record(package, item, batch, counters):
    record_data = item['record']
    record_path = record_data['path']
    expected_digest = item['digest']
    snapshot_hash = item['snapshot_hash']

    existing_record = ImportedDocumentRecord.objects.filter(
        snapshot_sha256=snapshot_hash
    ).first()

    if existing_record:
        state, _actual_digest = _stored_file_integrity(
            existing_record.original_file,
            expected_digest,
        )

        if state == 'intact':
            if existing_record.content_sha256 != expected_digest:
                existing_record.content_sha256 = expected_digest
                existing_record.save(update_fields=['content_sha256'])
            counters['skipped'] += 1
            return

        if state == 'unavailable':
            logger.error(
                'Could not verify imported document %s because storage is unavailable.',
                existing_record.pk,
            )
            counters['failed'] += 1
            return

        # The existing historical row is retained. Only its damaged/missing
        # file is replaced with the already checksum-verified backup content.
        file_data = package.read(record_path)
        if hashlib.sha256(file_data).hexdigest() != expected_digest:
            raise ValueError('The recovery file failed its checksum verification.')

        restored = _restore_imported_document_file(
            existing_record,
            file_data,
            expected_digest,
        )
        if restored:
            counters['recovered'] += 1
        else:
            counters['skipped'] += 1
        return

    if _live_submission_matches_snapshot(item, expected_digest, snapshot_hash):
        counters['skipped'] += 1
        return

    original_filename = str(
        record_data.get('original_filename')
        or record_path.rsplit('/', 1)[-1]
    )[:512]
    file_data = package.read(record_path)

    if hashlib.sha256(file_data).hexdigest() != expected_digest:
        raise ValueError('The document changed after checksum verification.')

    imported_record = ImportedDocumentRecord(
        batch=batch,
        original_filename=original_filename,
        snapshot=record_data,
        source_record_id=str(record_data.get('record_id', ''))[:64],
        content_sha256=expected_digest,
        snapshot_sha256=snapshot_hash,
        faculty_key=item['faculty_key'],
        requirement_key=item['requirement_key'],
        academic_year=item['academic_year'],
        semester=item['semester'],
    )

    stored_file_name = None
    try:
        with transaction.atomic():
            imported_record.original_file.save(
                get_valid_filename(original_filename) or 'document',
                ContentFile(file_data),
                save=False,
            )
            stored_file_name = imported_record.original_file.name
            imported_record.save()

        counters['imported'] += 1

    except IntegrityError:
        if stored_file_name:
            try:
                imported_record.original_file.storage.delete(stored_file_name)
            except Exception:
                logger.exception(
                    'Could not remove a duplicate import file %s.',
                    stored_file_name,
                )

        # Another import may have inserted this exact snapshot concurrently.
        existing_record = ImportedDocumentRecord.objects.filter(
            snapshot_sha256=snapshot_hash
        ).first()
        if not existing_record:
            raise

        state, _actual_digest = _stored_file_integrity(
            existing_record.original_file,
            expected_digest,
        )
        if state == 'intact':
            counters['skipped'] += 1
        elif state in {'missing', 'corrupt'}:
            restored = _restore_imported_document_file(
                existing_record,
                file_data,
                expected_digest,
            )
            counters['recovered' if restored else 'skipped'] += 1
        else:
            counters['failed'] += 1


def import_document_backup(upload, uploaded_by):
    counters = {
        'imported': 0,
        'recovered': 0,
        'skipped': 0,
        'failed': 0,
        'batch': None,
        'manifest_version': 1,
        'package_sha256': '',
    }
    batch = None
    verified_records = []

    if (
        not upload
        or not getattr(upload, 'name', '').lower().endswith('.zip')
        or upload.size > MAX_BACKUP_COMPRESSED_BYTES
    ):
        counters['failed'] = 1
        return counters

    valid_statuses = set(DocumentSubmission.SubmissionStatus.values)

    try:
        upload.seek(0)
        with zipfile.ZipFile(upload) as package:
            members = package.infolist()
            member_names = [member.filename for member in members]

            if sum(member.file_size for member in members) > MAX_BACKUP_UNCOMPRESSED_BYTES:
                raise ValueError(
                    'The uncompressed backup exceeds the 1 GB import limit.'
                )

            if (
                len(members) > MAX_BACKUP_ENTRIES
                or len(member_names) != len(set(member_names))
                or any(
                    name.startswith('/')
                    or '\\' in name
                    or '..' in name.split('/')
                    for name in member_names
                )
            ):
                raise ValueError(
                    'The archive contains unsafe paths or too many entries.'
                )

            manifest_info = package.getinfo('manifest.json')
            checksum_info = package.getinfo('checksums.sha256')

            if (
                manifest_info.is_dir()
                or checksum_info.is_dir()
                or manifest_info.file_size > MAX_BACKUP_MANIFEST_BYTES
                or checksum_info.file_size > MAX_BACKUP_CHECKSUMS_BYTES
            ):
                raise ValueError(
                    'The backup manifest or checksum list is invalid or too large.'
                )

            manifest = json.loads(package.read(manifest_info))
            if not isinstance(manifest, dict):
                raise ValueError('The backup manifest is invalid.')

            manifest_version = manifest.get('version')
            counters['manifest_version'] = manifest_version or 1

            if (
                manifest.get('format') != 'isubmit-document-backup'
                or manifest_version not in (1, 2)
            ):
                raise ValueError('Unsupported backup format.')

            records = manifest.get('documents', [])
            if (
                not isinstance(records, list)
                or len(records) > MAX_BACKUP_DOCUMENTS
            ):
                raise ValueError(
                    'The backup manifest contains an invalid number of records.'
                )

            expected_checksums = {}
            checksum_text = package.read(checksum_info).decode('utf-8')

            for line in checksum_text.splitlines():
                if not line:
                    continue

                try:
                    digest, path = line.split('  ', 1)
                    int(digest, 16)
                except (ValueError, TypeError):
                    raise ValueError('The backup checksum list is malformed.')

                if len(digest) != 64 or path in expected_checksums:
                    raise ValueError('The backup checksum list is malformed.')

                expected_checksums[path] = digest.lower()

            for record_data in records:
                if not isinstance(record_data, dict):
                    counters['skipped'] += 1
                    continue

                if (
                    record_data.get('kind') != 'submission'
                    or record_data.get('status') not in valid_statuses
                ):
                    # DraftUpload and unsupported record types are intentionally
                    # ignored. The backup contains only DocumentSubmission rows.
                    counters['skipped'] += 1
                    continue

                record_path = record_data.get('path')
                if (
                    not isinstance(record_path, str)
                    or not record_path.startswith('documents/submissions/')
                    or record_path not in member_names
                ):
                    raise ValueError(
                        'A document entry references an invalid or missing archive file.'
                    )

                member = package.getinfo(record_path)
                if (
                    member.is_dir()
                    or member.file_size > MAX_BACKUP_DOCUMENT_BYTES
                ):
                    raise ValueError(
                        'A document is a directory entry or exceeds '
                        'the 50 MB per-file limit.'
                    )

                with package.open(member, 'r') as source:
                    actual_digest = _sha256_stream(source)

                if (
                    expected_checksums.get(record_path) != actual_digest
                    or record_data.get('sha256') != actual_digest
                ):
                    raise ValueError('A document checksum did not match.')

                faculty_email = str(
                    record_data.get('faculty_email') or ''
                ).strip().casefold()
                faculty_id = str(
                    record_data.get('faculty_id') or ''
                ).strip()
                faculty_name = str(
                    record_data.get('faculty_name') or ''
                ).strip().casefold()
                requirement_title = str(
                    record_data.get('requirement_title') or ''
                ).strip()
                academic_year = str(
                    record_data.get('academic_year') or ''
                ).strip()
                semester = str(
                    record_data.get('semester') or ''
                ).strip()

                if not (faculty_email or faculty_id or faculty_name):
                    raise ValueError(
                        'A document is missing its faculty identity.'
                    )

                if not (requirement_title and academic_year and semester):
                    raise ValueError(
                        'A document is missing its requirement or academic-period details.'
                    )

                faculty_identity = (
                    f'email:{faculty_email}' if faculty_email
                    else f'name:{faculty_name}' if faculty_name
                    else f'id:{faculty_id}'
                )
                faculty_key = hashlib.sha256(
                    faculty_identity.encode('utf-8')
                ).hexdigest()

                verified_records.append({
                    'record': record_data,
                    'digest': actual_digest,
                    'snapshot_hash': _document_snapshot_fingerprint(record_data),
                    'faculty_email': faculty_email,
                    'faculty_id': faculty_id,
                    'faculty_name': faculty_name,
                    'faculty_key': faculty_key,
                    'requirement_title': requirement_title,
                    'requirement_key': requirement_title.casefold(),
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
        counters['package_sha256'] = package_hash

        if verified_records:
            batch = DocumentArchiveBatch.objects.filter(
                package_sha256=package_hash
            ).first()

            if batch is None:
                try:
                    with transaction.atomic():
                        batch = DocumentArchiveBatch.objects.create(
                            uploaded_by=uploaded_by,
                            source_filename=upload.name[:255],
                            manifest_version=manifest_version,
                            record_count=0,
                            checksum_verified=True,
                            package_sha256=package_hash,
                        )
                except IntegrityError:
                    batch = DocumentArchiveBatch.objects.get(
                        package_sha256=package_hash
                    )

        upload.seek(0)
        with zipfile.ZipFile(upload) as package:
            for item in verified_records:
                try:
                    _import_verified_record(
                        package,
                        item,
                        batch,
                        counters,
                    )
                except Exception:
                    logger.exception(
                        'Unable to import or recover document %s.',
                        item['record'].get('record_id'),
                    )
                    counters['failed'] += 1

    except Exception:
        logger.exception('Document backup import failed.')
        counters['failed'] += 1

    if batch and batch.pk:
        try:
            batch.record_count = batch.documents.count()
            batch.save(update_fields=['record_count'])

            if batch.record_count == 0:
                batch.delete()
                batch = None
        except Exception:
            logger.exception('Could not update the imported backup batch count.')
            counters['failed'] += 1

    counters['batch'] = batch
    return counters
