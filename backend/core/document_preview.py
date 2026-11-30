"""Private file previews, called only after the viewer checks document access."""
import hashlib
import logging
import os
import tempfile
from pathlib import Path

from django.conf import settings
from django.http import FileResponse
from django.shortcuts import render
from django.utils.cache import patch_cache_control

from core.document_conversion import DocumentConversionError, convert_to_pdf

logger = logging.getLogger(__name__)
OFFICE_TYPES = {'.docx', '.xlsx', '.doc', '.xls'}


def document_preview_response(request, document_file):
    suffix = Path(document_file.name).suffix.lower() if document_file else ''
    try:
        if suffix == '.pdf':
            response = FileResponse(document_file.open('rb'), content_type='application/pdf')
        elif suffix in OFFICE_TYPES:
            # Work with storage streams: S3-backed files do not have a local .path.
            cache_dir = Path(getattr(settings, 'DOCUMENT_PREVIEW_CACHE_DIR',
                                     Path(tempfile.gettempdir()) / 'isubmit-document-previews'))
            cache_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix='conversion-', dir=cache_dir) as work:
                source = Path(work) / f'document{suffix}'
                digest = hashlib.sha256()
                digest.update(suffix.encode())
                with document_file.open('rb') as uploaded, source.open('wb') as local:
                    for chunk in iter(lambda: uploaded.read(1024 * 1024), b''):
                        digest.update(chunk)
                        local.write(chunk)
                cached_pdf = cache_dir / f'{digest.hexdigest()}.pdf'
                if not cached_pdf.exists():
                    converted = convert_to_pdf(source, Path(work) / 'pdf')
                    # Publish complete files atomically, even for simultaneous requests.
                    os.replace(converted, cached_pdf)
                response = FileResponse(cached_pdf.open('rb'), content_type='application/pdf')
        else:
            raise DocumentConversionError('Unsupported preview type')
        response['Content-Disposition'] = 'inline; filename="preview.pdf"'
    except (DocumentConversionError, OSError):
        logger.warning('Document preview unavailable', exc_info=True)
        response = render(request, 'shared/document_preview_unavailable.html', {
            'document_file': document_file,
        }, status=422)
    patch_cache_control(response, private=True, no_store=True)
    response['X-Content-Type-Options'] = 'nosniff'
    return response
