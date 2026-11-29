from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from core.global_search import (
    RESULT_LIMIT,
    can_use_advanced_search,
    dashboard_url_for,
    search_portal,
)


@login_required
@require_GET
def global_search_suggestions(request):
    results = search_portal(
        request.user,
        query=request.GET.get('q', ''),
        limit=RESULT_LIMIT,
        faculty_name=request.GET.get('faculty_name', ''),
        document_title=request.GET.get('document_title', ''),
    )
    return JsonResponse(results)


@login_required
@require_GET
def global_search_results(request):
    query = ' '.join(request.GET.get('q', '').split())
    faculty_name = ' '.join(request.GET.get('faculty_name', '').split())
    document_title = ' '.join(request.GET.get('document_title', '').split())
    results = search_portal(
        request.user,
        query=query,
        faculty_name=faculty_name,
        document_title=document_title,
    )
    context = {
        'query': query,
        'faculty_name': faculty_name,
        'document_title': document_title,
        'has_search': bool(query or faculty_name or document_title),
        'dashboard_url': dashboard_url_for(request.user),
        'can_advanced_search': can_use_advanced_search(request.user),
        **results,
    }
    return render(request, 'shared/global_search_results.html', context)
