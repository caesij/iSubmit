from django.urls import path

from access_attempts import views

app_name = 'access_attempts'

urlpatterns = [
    path('', views.access_attempts_view, name='access_attempts'),
    path('<int:attempt_id>/reset/', views.reset_access_attempt_view, name='reset_access_attempt'),
]
