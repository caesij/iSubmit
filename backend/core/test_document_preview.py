import io
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import Mock, patch
from zipfile import ZipFile

from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, SimpleTestCase

from core.document_conversion import DocumentConversionError
from core.document_preview import document_preview_response


def upload(name, content):
    return SimpleNamespace(name=name, open=lambda mode: io.BytesIO(content), url='/media/original')


class DocumentPreviewTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get('/viewer/?preview=1')
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings_override = self.settings(DOCUMENT_PREVIEW_CACHE_DIR=self.temp.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

    def read(self, response):
        try:
            return b''.join(response.streaming_content)
        finally:
            response.close()

    def test_pdf_streams_directly_and_is_private(self):
        with patch('core.document_preview.convert_to_pdf') as converter:
            response = document_preview_response(self.request, upload('test.PDF', b'%PDF-test'))
            self.assertEqual(self.read(response), b'%PDF-test')
            self.assertEqual(response['Content-Type'], 'application/pdf')
            self.assertIn('no-store', response['Cache-Control'])
            converter.assert_not_called()

    def test_office_cache_reused_and_invalidated_when_contents_change(self):
        def convert(source, output):
            output.mkdir()
            target = output / 'document.pdf'
            target.write_bytes(b'%PDF-converted')
            return target
        with patch('core.document_preview.convert_to_pdf', side_effect=convert) as converter:
            for content in [b'original', b'original', b'replacement']:
                response = document_preview_response(self.request, upload('test.xlsx', content))
                self.assertEqual(self.read(response), b'%PDF-converted')
            self.assertEqual(converter.call_count, 2)

    def test_conversion_failure_keeps_download_available(self):
        with patch('core.document_preview.convert_to_pdf', side_effect=DocumentConversionError('broken')):
            response = document_preview_response(self.request, upload('test.docx', b'broken'))
        self.assertEqual(response.status_code, 422)
        self.assertContains(response, 'Download original file', status_code=422)
        self.assertContains(response, '/media/original', status_code=422)

    def test_all_preview_views_still_require_page_permission(self):
        from faculty_portal.views.core.submission_bin_views import view_document
        from faculty_portal.views.core.my_submissions_views import view_my_submitted_document
        from faculty_portal.views.core.my_documents_views import document_file_view
        from admin_staff_portal.views.core.document_repo_views import document_file_view as admin_view
        from admin_staff_portal.views.core.faculty_submission_views import review_submission
        self.request.user = Mock(is_authenticated=True)
        self.request.user.has_perms.return_value = False
        self.request.user.has_perm.return_value = False
        for view in [view_document, view_my_submitted_document, document_file_view, admin_view, review_submission]:
            with self.subTest(view=view.__module__), self.assertRaises(PermissionDenied):
                view(self.request, '00000000-0000-0000-0000-000000000001')

    @skipUnless(shutil.which('libreoffice') or shutil.which('soffice'), 'LibreOffice unavailable')
    def test_real_word_and_excel_previews(self):
        # Minimal valid OOXML files exercise the installed renderer, not a mocked PDF.
        for suffix in ['docx', 'xlsx']:
            with self.subTest(suffix=suffix):
                payload = io.BytesIO()
                with ZipFile(payload, 'w') as archive:
                    if suffix == 'docx':
                        part = 'word/document.xml'
                        content_type = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml'
                        archive.writestr(part, '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Word preview test</w:t></w:r></w:p></w:body></w:document>')
                        extra = ''
                    else:
                        part = 'xl/workbook.xml'
                        content_type = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml'
                        archive.writestr(part, '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Grades" sheetId="1" r:id="rId1"/></sheets></workbook>')
                        archive.writestr('xl/_rels/workbook.xml.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
                        archive.writestr('xl/worksheets/sheet1.xml', '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>Excel preview test</t></is></c></row></sheetData></worksheet>')
                        extra = '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                    archive.writestr('[Content_Types].xml', f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/{part}" ContentType="{content_type}"/>{extra}</Types>')
                    archive.writestr('_rels/.rels', f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="{part}"/></Relationships>')
                response = document_preview_response(self.request, upload(f'test.{suffix}', payload.getvalue()))
                self.assertEqual(response.status_code, 200)
                pdf = self.read(response)
                self.assertTrue(pdf.startswith(b'%PDF-'))
                import fitz
                with fitz.open(stream=pdf, filetype='pdf') as document:
                    self.assertIn('preview test', ''.join(page.get_text() for page in document))
