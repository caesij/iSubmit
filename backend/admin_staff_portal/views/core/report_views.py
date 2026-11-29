from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from accounts.decorators import access_required
from admin_staff_portal.services.compliance_report import get_compliance_report_data


@access_required('generate_compliance_reports')
@require_http_methods(['GET'])
def compliance_report_view(request):
    context = get_compliance_report_data()
    
    return render(request, 'admin_staff_portal/core/compliance_report.html', context)
