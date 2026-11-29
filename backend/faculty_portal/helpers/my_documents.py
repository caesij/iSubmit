from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import render

from admin_staff_portal.helpers.doc_repo_search import order_by_submitted_at, search_documents
from submissions.models import SubmissionPeriod
from submissions.querysets import active_document_queryset


def _render_repository(
    request,
    submissions,
    template_name,
    academic_year='',
    document_type='',
):
    submissions = active_document_queryset(submissions).select_related(
        'requirement__period',
        'slot__program',
        'slot__course',
    )

    sort_by = request.GET.get('sort_by', 'newest')
    search_query = request.GET.get('q', '').strip()

    if academic_year:
        submissions = submissions.filter(
            requirement__period__academic_year=academic_year
        )

    if document_type:
        submissions = submissions.filter(
            document_file__iendswith=f'.{document_type.lower()}'
        )

    if search_query:
        submissions = search_documents(submissions, search_query, sort_by)
    else:
        submissions = order_by_submitted_at(submissions, sort_by)

    page_obj = Paginator(submissions, 7).get_page(request.GET.get('page'))
    if not page_obj.object_list:
        messages.info(request, 'No documents match your filters.')

    context = {
        'submissions': page_obj,
        'page_obj': page_obj,
        'is_paginated': page_obj.has_other_pages(),
        'academic_years': (
            submissions.values_list(
                'requirement__period__academic_year', flat=True
            )
            .distinct()
            .order_by('-requirement__period__academic_year')
        ),
        'document_type_choices': ['PDF', 'DOCX', 'XLSX'],
        'selected_academic_year': academic_year,
        'selected_document_type': document_type,
        'selected_sort_by': sort_by,
        'search_query': search_query,
    }

    return render(request, template_name, context)
