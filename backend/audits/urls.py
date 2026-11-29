from django.urls import path

from audits import views

app_name = 'audits'

urlpatterns = [
    path('', views.audit_trail_view, name='audit_trail'),
    path('access-attempts/', views.access_attempts_view, name='access_attempts'),
    path('access-attempts/<int:attempt_id>/reset/', views.reset_access_attempt_view, name='reset_access_attempt'),
]
