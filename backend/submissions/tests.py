from datetime import datetime
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase

from submissions.models import DocumentSubmission


class DocumentSubmissionDeadlineTests(SimpleTestCase):
    def test_submitted_at_prefers_latest_resubmission(self):
        original = datetime(2026, 11, 20, 9, 0)
        revised = datetime(2026, 11, 22, 9, 0)
        submission = SimpleNamespace(
            initially_submitted_at=original,
            resubmitted_at=revised,
        )

        self.assertEqual(DocumentSubmission.submitted_at.fget(submission), revised)

    def test_is_late_uses_latest_submitted_version(self):
        deadline = datetime(2026, 11, 21, 17, 0)
        submission = SimpleNamespace(
            submitted_at=datetime(2026, 11, 22, 9, 0),
            requirement=SimpleNamespace(deadline=deadline),
        )

        self.assertTrue(DocumentSubmission.is_late.fget(submission))

    def test_submission_at_deadline_is_not_late(self):
        deadline = datetime(2026, 11, 21, 17, 0)
        submission = SimpleNamespace(
            submitted_at=deadline,
            requirement=SimpleNamespace(deadline=deadline),
        )

        self.assertFalse(DocumentSubmission.is_late.fget(submission))

class SubmissionFileValidationTests(SimpleTestCase):
    def test_unsupported_extension_has_an_explicit_error(self):
        from submissions.forms import DraftUploadForm

        form = DraftUploadForm(files={
            'draft_file': SimpleUploadedFile('notes.txt', b'plain text'),
        })

        self.assertFalse(form.is_valid())
        self.assertEqual(
            form.errors['draft_file'][0],
            'This file type is not supported. Please upload a PDF, DOCX, or XLSX file.',
        )

    def test_oversized_file_has_the_same_explicit_error_as_the_frontend(self):
        from submissions.forms import DraftUploadForm, MAX_UPLOAD_SIZE_ERROR_MESSAGE, MAX_UPLOAD_SIZE

        form = DraftUploadForm(files={
            'draft_file': SimpleUploadedFile('large.pdf', b'x' * (MAX_UPLOAD_SIZE + 1)),
        })

        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors['draft_file'][0], MAX_UPLOAD_SIZE_ERROR_MESSAGE)

    def test_corrupt_office_file_has_an_explicit_error(self):
        from submissions.forms import DraftUploadForm

        form = DraftUploadForm(files={
            'draft_file': SimpleUploadedFile('broken.docx', b'not-a-docx-package'),
        })

        self.assertFalse(form.is_valid())
        self.assertEqual(
            form.errors['draft_file'][0],
            'The uploaded document is invalid or corrupted.',
        )

    def _office_upload(self, extension):
        office_parts = {
            '.docx': (
                'word/document.xml',
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body/></w:document>',
                'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml',
            ),
            '.xlsx': (
                'xl/workbook.xml',
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>',
                'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml',
            ),
        }
        part, document_xml, content_type = office_parts[extension]
        payload = BytesIO()
        with ZipFile(payload, 'w') as package:
            package.writestr(
                '[Content_Types].xml',
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                f'<Override PartName="/{part}" ContentType="{content_type}"/>'
                '</Types>',
            )
            package.writestr(part, document_xml)
        return SimpleUploadedFile(f'test{extension}', payload.getvalue())

    def test_valid_office_files_are_accepted_and_rewound(self):
        from submissions.forms import validate_submission_file

        for extension in ('.docx', '.xlsx'):
            with self.subTest(extension=extension):
                uploaded_file = self._office_upload(extension)
                self.assertIs(validate_submission_file(uploaded_file), uploaded_file)
                self.assertEqual(uploaded_file.tell(), 0)

    def test_renamed_or_corrupt_office_files_are_rejected(self):
        from submissions.forms import validate_submission_file

        invalid_files = (
            ('.docx', b'%PDF-not-a-docx'),
            ('.xlsx', b'not-an-office-file'),
        )
        for extension, content in invalid_files:
            with self.subTest(extension=extension):
                uploaded_file = SimpleUploadedFile(f'fake{extension}', content)
                with self.assertRaises(ValidationError):
                    validate_submission_file(uploaded_file)

    def test_valid_pdf_is_accepted_and_rewound(self):
        import fitz
        from submissions.forms import validate_submission_file

        document = fitz.open()
        document.new_page().insert_text((72, 72), 'iSubmit validation test')
        content = document.tobytes()
        document.close()

        uploaded_file = SimpleUploadedFile('valid.pdf', content)
        self.assertIs(validate_submission_file(uploaded_file), uploaded_file)
        self.assertEqual(uploaded_file.tell(), 0)

    def test_corrupt_pdf_is_rejected(self):
        from submissions.forms import validate_submission_file

        uploaded_file = SimpleUploadedFile('corrupt.pdf', b'%PDF-this-is-not-a-valid-pdf')
        with self.assertRaises(ValidationError):
            validate_submission_file(uploaded_file)
