from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from faculty_portal.helpers.submission_bin import (
    _is_pdf,
    _original_filename,
    _submission_block_reason,
    _supports_direct_extraction,
    build_rows,
)
from submissions.models import DocumentMetadata


class SupportedUploadTypeTests(SimpleTestCase):
    def test_pdf_extension_check_is_case_insensitive(self):
        self.assertTrue(_is_pdf('faculty-document.PDF'))
        self.assertFalse(_is_pdf('faculty-document.docx'))

    def test_direct_extraction_support_matches_accepted_document_formats(self):
        for filename in ('report.pdf', 'report.docx', 'report.xlsx'):
            with self.subTest(filename=filename):
                self.assertTrue(_supports_direct_extraction(filename))

        self.assertFalse(_supports_direct_extraction('report.doc'))
        self.assertFalse(_supports_direct_extraction('report.exe'))


class SubmissionPreparationTests(SimpleTestCase):
    def _row(self, *, enabled=True, metadata=None):
        return {
            'requirement': SimpleNamespace(text_extraction_enabled=enabled, validation_enabled=False),
            'metadata': metadata,
        }

    def test_text_extraction_disabled_does_not_block_submission(self):
        self.assertIsNone(_submission_block_reason(self._row(enabled=False)))

    def test_missing_metadata_blocks_required_text_extraction(self):
        self.assertIn('could not finish preparing', _submission_block_reason(self._row()))

    def test_pending_and_processing_extraction_block_submission(self):
        for status in (
            DocumentMetadata.TextExtractionStatus.PENDING,
            DocumentMetadata.TextExtractionStatus.PROCESSING,
        ):
            with self.subTest(status=status):
                metadata = SimpleNamespace(text_extraction_status=status, text_extraction_error='')
                self.assertIn('still being prepared', _submission_block_reason(self._row(metadata=metadata)))

    def test_failed_extraction_surfaces_its_error(self):
        metadata = SimpleNamespace(
            text_extraction_status=DocumentMetadata.TextExtractionStatus.FAILED,
            text_extraction_error='The file is unreadable.',
        )

        self.assertEqual(_submission_block_reason(self._row(metadata=metadata)), 'The file is unreadable.')

    def test_completed_extraction_allows_submission(self):
        metadata = SimpleNamespace(
            text_extraction_status=DocumentMetadata.TextExtractionStatus.COMPLETED,
            text_extraction_error='',
        )

        self.assertIsNone(_submission_block_reason(self._row(metadata=metadata)))

    def test_nlp_processing_blocks_submission_until_validation_completes(self):
        row = {
            'requirement': SimpleNamespace(text_extraction_enabled=False, validation_enabled=True),
            'metadata': SimpleNamespace(
                text_extraction_status=DocumentMetadata.TextExtractionStatus.COMPLETED,
                text_extraction_error='',
                validation_status=DocumentMetadata.ValidationStatus.PROCESSING,
                validation_error='',
                faculty_reviewed_at=None,
            ),
        }

        self.assertIn('NLP processing is still in progress', _submission_block_reason(row))

    def test_completed_nlp_requires_faculty_review(self):
        row = {
            'requirement': SimpleNamespace(text_extraction_enabled=False, validation_enabled=True),
            'metadata': SimpleNamespace(
                text_extraction_status=DocumentMetadata.TextExtractionStatus.COMPLETED,
                text_extraction_error='',
                validation_status=DocumentMetadata.ValidationStatus.COMPLETED,
                validation_error='',
                faculty_reviewed_at=None,
            ),
        }

        self.assertIn('Mark as Reviewed', _submission_block_reason(row))

    def test_reviewed_nlp_document_can_be_submitted(self):
        row = {
            'requirement': SimpleNamespace(text_extraction_enabled=False, validation_enabled=True),
            'metadata': SimpleNamespace(
                text_extraction_status=DocumentMetadata.TextExtractionStatus.COMPLETED,
                text_extraction_error='',
                validation_status=DocumentMetadata.ValidationStatus.COMPLETED,
                validation_error='',
                faculty_reviewed_at=object(),
            ),
        }

        self.assertIsNone(_submission_block_reason(row))

    def test_failed_nlp_blocks_submission_with_validation_error(self):
        row = {
            'requirement': SimpleNamespace(text_extraction_enabled=False, validation_enabled=True),
            'metadata': SimpleNamespace(
                text_extraction_status=DocumentMetadata.TextExtractionStatus.COMPLETED,
                text_extraction_error='',
                validation_status=DocumentMetadata.ValidationStatus.FAILED,
                validation_error='The document could not be validated.',
                faculty_reviewed_at=None,
            ),
        }

        self.assertEqual(
            _submission_block_reason(row),
            'The document could not be validated.',
        )

    def test_original_filename_uses_metadata_then_storage_name(self):
        draft = SimpleNamespace(draft_file=SimpleNamespace(name='drafts/user_1/revised.pdf'))
        metadata = SimpleNamespace(original_filename='original-name.pdf')

        self.assertEqual(_original_filename(draft, metadata), 'original-name.pdf')
        self.assertEqual(_original_filename(draft, None), 'revised.pdf')


class NeedsRevisionUploadRowTests(SimpleTestCase):
    def test_returned_submission_is_exposed_as_a_resubmission_row(self):
        slot = SimpleNamespace(id=12, requirement=SimpleNamespace())
        returned_submission = SimpleNamespace(pk='returned-submission')

        with (
            patch(
                'faculty_portal.helpers.submission_bin._load_drafts_with_metadata',
                return_value=({}, {}),
            ),
            patch(
                'faculty_portal.helpers.submission_bin._load_needs_revision',
                return_value={slot.id: returned_submission},
            ),
        ):
            rows = build_rows(SimpleNamespace(pk='faculty'), [slot], include_history=False)

        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['is_resubmission'])
        self.assertIs(rows[0]['submission'], returned_submission)
        self.assertIs(rows[0]['needs_revision_submission'], returned_submission)
