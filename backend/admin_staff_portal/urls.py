from django.urls import path
from admin_staff_portal import views
from core.global_search_views import global_search_results, global_search_suggestions

app_name = 'admin_staff_portal'

urlpatterns = [
    # Global Search URLs
    path('search/', global_search_results, name='global_search_results'),
    path('search/suggestions/', global_search_suggestions, name='global_search_suggestions'),
    
    # Dashboard URLs
    path('management-dashboard/', views.management_dashboard_view, name='management_dashboard'),
    path('management-dashboard/data/', views.management_dashboard_data_view, name='management_dashboard_data'),
    path('reviewer-dashboard/', views.reviewer_dashboard_view, name='reviewer_dashboard'),
    path('reviewer-dashboard/data/', views.reviewer_dashboard_data_view, name='reviewer_dashboard_data'),
    path('compliance-report/', views.compliance_report_view, name='compliance_report'),
    
    # Document Repo URLs
    path('documents/document_repository/', views.document_repo_view, name='document_repo'),
    path('documents/backup/export/', views.export_document_backup_view, name='export_document_backup'),
    path('documents/backup/import/', views.import_document_backup_view, name='import_document_backup'),
    path('documents/backup/imported/', views.imported_document_archive_view, name='imported_document_archive'),
    path('documents/backup/imported/<int:record_id>/view/', views.imported_document_file_view, name='imported_document_file_view'),
    path('documents/backup/imported/<int:record_id>/download/', views.imported_document_download_view, name='imported_document_download'),
    path('documents/document_archive/', views.document_archive_view, name='document_archive'),
    path('documents/<uuid:document_id>/archive/', views.archive_document_view, name='archive_document'),
    path('documents/<uuid:document_id>/restore/', views.restore_document_view, name='restore_document'),
    path('documents/<uuid:document_id>/permanently-delete/', views.permanently_delete_document_view, name='permanently_delete_document'),
    path('documents/bulk/archive/', views.bulk_archive_document_view, name='bulk_archive_documents'),
    path('documents/bulk/restore/', views.bulk_restore_document_view, name='bulk_restore_documents'),
    path('documents/bulk/permanently-delete/', views.bulk_permanently_delete_document_view, name='bulk_permanently_delete_documents'),
    path('documents/<uuid:document_id>/view/', views.document_file_view, name='document_file_view'),
    
    # Requirement Management (Submission Bin) URLs
    path('submissions/submission_bins/', views.requirements_list, name='requirements_list'),
    path('submissions/submission_bins/<int:requirement_id>/edit/', views.edit_requirement, name='edit_requirement'),
    path('submissions/submission_bins/<int:requirement_id>/template/', views.upload_requirement_template, name='upload_requirement_template'),
    path('submissions/submission_bins/<int:requirement_id>/template/download/', views.download_requirement_template, name='download_requirement_template'),
    path('submissions/submission_bins/period/new/', views.period_editor, name='create_period'),
    path('submissions/submission_bins/period/<int:period_id>/', views.period_detail, name='period_detail'),
    path('submissions/submission_bins/period/<int:period_id>/edit/', views.period_editor, name='edit_period'),
    path('submissions/submission_bins/period/<int:period_id>/toggle-status/', views.toggle_period_status, name='toggle_period_status'),
    path('submissions/submission_bins/<int:requirement_id>/toggle-status/', views.toggle_requirement_status, name='toggle_requirement_status'),

    # Faculty Submission URLs
    path('submissions/faculty_submissions/faculty_submissions_list/', views.faculty_submissions_list, name='faculty_submissions_list'),
    path('submissions/faculty_submissions/faculty_submission_bins/<uuid:faculty_id>/', views.faculty_submission_bins_view, name='faculty_submission_bins_view'),
    path('submissions/faculty_submissions/review/<uuid:submission_id>', views.review_submission, name='review_submission'),
    path('faculty-submissions/<uuid:submission_id>/mark-under-review/', views.mark_under_review_view, name='mark_under_review'),
    path('faculty-submissions/<uuid:submission_id>/mark-needs-revision/', views.mark_needs_revision_view, name='mark_needs_revision'),
    path('faculty-submissions/<uuid:submission_id>/mark-reviewed/', views.mark_reviewed_view, name='mark_reviewed'),
    path('faculty-submissions/<uuid:faculty_id>/approve-selected/', views.approve_selected_submissions_view, name='approve_selected_submissions'),

    # Settings URLs
    path('settings/preferences/', views.preferences_view, name='preferences'),
    path('settings/notification_settings/', views.notification_settings_view, name='notification_settings'),
    path('settings/account_and_security/', views.account_and_security_view, name='account_and_security'),
    
    # Profile URL
    path('profile/', views.profile_view, name='profile'),
]
