import hashlib
import json

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, TextField
from django.db.models.functions import Cast
from django.shortcuts import render, redirect
from django.utils.dateparse import parse_datetime

from accounts.models import FacultyProfile
from admin_staff_portal.helpers.doc_repo_search import order_by_submitted_at, search_documents
from submissions.models import (
    DocumentArchiveBatch,
    DocumentSubmission,
    ImportedDocumentRecord,
    SubmissionPeriod,
)


def _document_snapshot_fingerprint(snapshot):
    normalized = dict(snapshot)

    ignored_fields = (
        'path',
        'record_id',
        'exported_at',
        'faculty_id',
        'requirement_id',
    )

    for field in ignored_fields:
        normalized.pop(field, None)

    payload = json.dumps(
        normalized,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=False,
        default=str,
    )

    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def _iso(value):
    return value.isoformat() if value else None


def _build_document_backup_snapshot(item, archive_path, checksum, exported_at=None):
    metadata_versions = sorted(
        item.metadata_versions.all(),
        key=lambda metadata: (metadata.version_number, metadata.pk),
    )

    revisions = sorted(
        item.revisions.all(),
        key=lambda revision: revision.version_number,
    )

    return {
        'kind': 'submission',
        'path': archive_path,
        'sha256': checksum,
        'record_id': str(item.pk),
        'original_filename': item.document_file.name.rsplit('/', 1)[-1],

        'faculty_id': str(item.faculty_id),
        'faculty_name': item.faculty.get_full_name(),
        'faculty_email': item.faculty.email,

        'requirement_id': item.requirement_id,
        'requirement_title': item.requirement.requirement_title,
        'requirement_applies_to': item.requirement.get_applies_to_display(),
        'requirement_unit': item.requirement.get_unit_display(),

        'applies_to': item.slot.label if item.slot else None,

        'academic_year': item.requirement.period.academic_year,
        'semester': item.requirement.period.semester,

        'status': item.status,
        'status_display': item.get_status_display(),

        'initially_submitted_at': _iso(item.initially_submitted_at),
        'reviewed_at': _iso(item.reviewed_at),
        'review_remarks': item.review_remarks,
        'revisioned_at': _iso(item.revisioned_at),
        'resubmitted_at': _iso(item.resubmitted_at),

        'is_pinned': item.is_pinned,

        'reviewed_by': (
            item.reviewed_by.get_full_name()
            if item.reviewed_by else None
        ),

        'approved_at': _iso(item.approved_at),

        'approved_by': (
            item.approved_by.get_full_name()
            if item.approved_by else None
        ),

        'is_archived': item.is_archived,
        'archived_at': _iso(item.archived_at),
        'archive_expires_at': _iso(item.archive_expires_at),

        'text_extraction_enabled': item.requirement.text_extraction_enabled,
        'validation_enabled': item.requirement.validation_enabled,
        'validation_instructions': item.requirement.validation_instructions,
        
        'exported_at': _iso(exported_at),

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
                'text_extraction_completed_at': _iso(
                    metadata.text_extraction_completed_at
                ),

                'validation_status': metadata.validation_status,
                'validation_result': metadata.validation_result,
                'validation_error': metadata.validation_error,
                'validation_completed_at': _iso(
                    metadata.validation_completed_at
                ),

                'faculty_reviewed_at': _iso(metadata.faculty_reviewed_at),
                'created_at': _iso(metadata.created_at),
                'updated_at': _iso(metadata.updated_at),
            }
            for metadata in metadata_versions
        ],

        'revisions': [
            {
                'version_number': revision.version_number,
                'uploaded_at': _iso(revision.uploaded_at),
                'reviews': [
                    {
                        'reviewer': (
                            review.reviewed_by.get_full_name()
                            if review.reviewed_by else None
                        ),
                        'remarks': review.remarks,
                        'reviewed_at': _iso(review.reviewed_at),
                    }
                    for review in sorted(
                        revision.reviews.all(),
                        key=lambda review: review.reviewed_at,
                    )
                ],
            }
            for revision in revisions
        ],
    }


def get_imported_document_archive_context(request):
    records = ImportedDocumentRecord.objects.select_related(
        'batch',
        'batch__uploaded_by',
    ).all()

    search_query = request.GET.get('q', '').strip()
    academic_year_filter = request.GET.get('academic_year', '').strip()
    semester_filter = request.GET.get('semester', '').strip()
    status_filter = request.GET.get('status', '').strip()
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

    if status_filter in DocumentSubmission.SubmissionStatus.values:
        records = records.filter(snapshot__status=status_filter)
    else:
        status_filter = ''

    if batch_filter.isdigit():
        records = records.filter(batch_id=int(batch_filter))
    else:
        batch_filter = ''

    records = records.order_by('-created_at', '-pk')
    result_count = records.count()
    page_obj = Paginator(records, 25).get_page(request.GET.get('page'))

    semester_labels = dict(SubmissionPeriod.Semester.choices)
    page_records = list(page_obj.object_list)
    for record in page_records:
        record.semester_display = semester_labels.get(
            record.semester,
            record.semester or '—',
        )

    query_params = request.GET.copy()
    query_params.pop('page', None)

    return {
        'records': page_records,
        'page_obj': page_obj,
        'search_query': search_query,
        'selected_academic_year': academic_year_filter,
        'selected_semester': semester_filter,
        'selected_status': status_filter,
        'selected_batch': batch_filter,
        'academic_years': ImportedDocumentRecord.objects.exclude(
            academic_year=''
        ).values_list(
            'academic_year', flat=True
        ).distinct().order_by('-academic_year'),
        'semester_choices': SubmissionPeriod.Semester.choices,
        'status_choices': DocumentSubmission.SubmissionStatus.choices,
        'batches': DocumentArchiveBatch.objects.order_by(
            '-imported_at'
        ).only('pk', 'source_filename', 'imported_at'),
        'result_count': result_count,
        'total_count': ImportedDocumentRecord.objects.count(),
        'query_string': query_params.urlencode(),
    }


def _parsed_snapshot_date(value):
    if not isinstance(value, str):
        return None

    try:
        return parse_datetime(value)
    except (TypeError, ValueError):
        return None


def get_imported_document_file_context(record):
    snapshot = record.snapshot if isinstance(record.snapshot, dict) else {}

    raw_metadata_versions = snapshot.get('metadata_versions')
    metadata_versions = []

    if isinstance(raw_metadata_versions, list):
        for source_metadata in raw_metadata_versions:
            if not isinstance(source_metadata, dict):
                continue

            metadata = dict(source_metadata)
            for field_name in (
                'text_extraction_completed_at',
                'validation_completed_at',
                'faculty_reviewed_at',
                'created_at',
                'updated_at',
            ):
                metadata[f'{field_name}_display'] = _parsed_snapshot_date(
                    metadata.get(field_name)
                )
            metadata_versions.append(metadata)

    def metadata_version(metadata):
        try:
            return int(metadata.get('version_number') or 0)
        except (TypeError, ValueError):
            return 0

    latest_metadata = max(
        metadata_versions,
        key=metadata_version,
        default={},
    )

    raw_revisions = snapshot.get('revisions')
    revisions = []
    if isinstance(raw_revisions, list):
        for source_revision in raw_revisions:
            if not isinstance(source_revision, dict):
                continue

            revision = dict(source_revision)
            revision['uploaded_at_display'] = _parsed_snapshot_date(
                revision.get('uploaded_at')
            )

            raw_reviews = revision.get('reviews')
            reviews = []
            if isinstance(raw_reviews, list):
                for source_review in raw_reviews:
                    if not isinstance(source_review, dict):
                        continue

                    review = dict(source_review)
                    review['reviewed_at_display'] = _parsed_snapshot_date(
                        review.get('reviewed_at')
                    )
                    reviews.append(review)

            revision['reviews'] = reviews
            revisions.append(revision)

    uploaded_by = record.batch.uploaded_by
    imported_by_name = 'Former user'
    if uploaded_by:
        imported_by_name = (
            uploaded_by.get_full_name().strip()
            or uploaded_by.get_username()
            or 'Former user'
        )

    semester_display = dict(SubmissionPeriod.Semester.choices).get(
        record.semester,
        record.semester or '—',
    )

    return {
        'record': record,
        'snapshot': snapshot,
        'semester_display': semester_display,
        'latest_metadata': latest_metadata,
        'metadata_versions': metadata_versions,
        'revisions': revisions,
        'imported_by_name': imported_by_name,
        'archived_at': _parsed_snapshot_date(snapshot.get('archived_at')),
        'archive_expires_at': _parsed_snapshot_date(
            snapshot.get('archive_expires_at')
        ),
        'submitted_at': _parsed_snapshot_date(
            snapshot.get('initially_submitted_at')
        ),
        'reviewed_at': _parsed_snapshot_date(snapshot.get('reviewed_at')),
        'approved_at': _parsed_snapshot_date(snapshot.get('approved_at')),
        'revisioned_at': _parsed_snapshot_date(snapshot.get('revisioned_at')),
        'resubmitted_at': _parsed_snapshot_date(snapshot.get('resubmitted_at')),
        'exported_at': _parsed_snapshot_date(snapshot.get('exported_at')),
        'back_url_name': 'admin_staff_portal:imported_document_archive',
    }

def _document_redirect(archived):
    return redirect(
        'admin_staff_portal:document_archive'
        if archived
        else 'admin_staff_portal:document_repo'
    )


def _selected_ids(request):
    return request.POST.getlist('document_ids')


def get_document_queryset(request, *, archived=False):
    params = request.GET
    submissions = (
        DocumentSubmission.objects.filter(
            status=DocumentSubmission.SubmissionStatus.APPROVED,
            is_archived=archived,
        )
        .select_related(
            'requirement__period',
            'faculty',
            'faculty__faculty_profile',
            'slot__program',
            'slot__course',
        )
    )

    semester = params.get('semester', '')
    if semester:
        submissions = submissions.filter(requirement__period__semester=semester)

    academic_year = params.get('academic_year', '')
    if academic_year:
        submissions = submissions.filter(
            requirement__period__academic_year=academic_year
        )

    faculty_type = params.get('faculty_type', '')
    if faculty_type:
        submissions = submissions.filter(
            faculty__faculty_profile__faculty_type=faculty_type
        )

    search_query = params.get('q', '').strip()
    sort_by = params.get('sort_by', 'newest')
    if search_query:
        return search_documents(submissions, search_query, sort_by)

    return order_by_submitted_at(submissions, sort_by)


def render_document_list(request, *, template_name, archived=False):
    submissions = get_document_queryset(request, archived=archived)
    page_obj = Paginator(submissions, 7).get_page(request.GET.get('page'))

    if not archived and not page_obj.object_list:
        messages.info(
            request,
            'No approved documents match your filters.',
        )

    return render(request, template_name, {
        'submissions': page_obj,
        'page_obj': page_obj,
        'is_paginated': page_obj.has_other_pages(),
        'is_archive': archived,
        'semesters': SubmissionPeriod.Semester.choices,
        'academic_years': (
            SubmissionPeriod.objects
            .values_list('academic_year', flat=True)
            .distinct()
            .order_by('-academic_year')
        ),
        'faculty_type_choices': FacultyProfile.FacultyType.choices,
        'selected_semester': request.GET.get('semester', ''),
        'selected_academic_year': request.GET.get('academic_year', ''),
        'selected_faculty_type': request.GET.get('faculty_type', ''),
        'selected_sort_by': request.GET.get('sort_by', 'newest'),
        'search_query': request.GET.get('q', '').strip(),
    })
