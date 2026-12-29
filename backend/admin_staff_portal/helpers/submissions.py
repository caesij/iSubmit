from submissions.models import active_q
from submissions.querysets import active_document_queryset

def get_active_submissions():
    return active_document_queryset().filter(active_q('requirement__'))
