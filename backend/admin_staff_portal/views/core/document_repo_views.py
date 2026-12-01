from core.document_preview import document_preview_response
import logging
from datetime import timedelta

from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from accounts.decorators import access_required, access_any_required
from audits.models import AuditEvent
from audits.services import record_audit_event
from submissions.models import DocumentMetadata, DocumentSubmission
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

    with transaction.atomic():
        documents = list(DocumentSubmission.objects.select_for_update().filter(
            id__in=document_ids,
            status=DocumentSubmission.SubmissionStatus.APPROVED,
            is_archived=True,
        ))
        
        faculty_ids = [document.faculty_id for document in documents]
        storage = DocumentSubmission._meta.get_field('document_file').storage
        file_names = [document.document_file.name for document in documents]

        try:
            for file_name in filter(None, file_names):
                storage.delete(file_name)
        except Exception:
            logger.exception('Could not delete selected archived document files.')
            messages.error(
                request,
                'One or more cloud files could not be deleted. No records were removed.',
            )
            return _document_redirect(True)

        if documents:
            record_audit_event(
                action=AuditEvent.Action.DOCUMENT_DELETE,
                description=f'Permanently deleted {len(documents)} archived document(s).',
                request=request,
                target_type='submissions.DocumentSubmission',
                target_label=f'{len(documents)} document(s)',
                metadata={'count': len(documents)},
            )
        DocumentSubmission.objects.filter(id__in=[document.id for document in documents]).delete()

        for faculty in User.objects.filter(pk__in=set(faculty_ids)):
            refresh_faculty_submission_bin(faculty)

    refresh_document_surfaces(faculty_ids)

    messages.success(request, f'{len(documents)} document(s) permanently deleted.')
    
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
