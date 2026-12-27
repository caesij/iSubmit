from django.urls import path

from audits import views

app_name = 'audits'

urlpatterns = [
    path('', views.audit_trail_view, name='audit_trail'),
    path('export/', views.export_audit_trail_view, name='export_audit_trail'),
    path('delete-oldest/', views.delete_oldest_audit_events_view, name='delete_oldest_audit_events'),
    path('access-attempts/', views.access_attempts_view, name='access_attempts'),
    path('access-attempts/<int:attempt_id>/reset/', views.reset_access_attempt_view, name='reset_access_attempt'),
]
