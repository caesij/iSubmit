from submissions.models import (
    DocumentSubmission,
    completed_submission_q,
)


def active_document_queryset(queryset=None):
    if queryset is None:
        queryset = DocumentSubmission.objects
    return queryset.filter(is_archived=False)


def compliance_document_queryset(queryset=None):
    """Active, non-archived submissions."""
    return active_document_queryset(queryset)


# Kept as a descriptive alias for callers that annotate upload-slot relations.
completed_submission_filter = completed_submission_q
