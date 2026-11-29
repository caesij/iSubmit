from datetime import datetime
from types import SimpleNamespace

from django.test import SimpleTestCase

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
