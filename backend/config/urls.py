from django.contrib import admin
from django.urls import path, include
from accounts.views import redirect_user_by_role
from django.shortcuts import redirect
from django.conf import settings
from django.conf.urls.static import static
from config.health import health_check

def root_redirect(request):
    if request.user.is_authenticated:
        return redirect_user_by_role(request.user)
    return redirect('accounts:login')

urlpatterns = [
    path('health/', health_check, name='health'),
    path('django-admin/', admin.site.urls),

    # Root Routing
    path('', root_redirect, name='root'),

    # Custom App Endpoints
    path('auth/', include('accounts.urls')),
    path('admin-portal/', include('admin_staff_portal.urls')),
    path('admin-portal/users/', include('user_management.urls')),
    path('admin-portal/programs/', include('programs.urls')),
    path('admin-portal/role_management/', include('role_management.urls')),
    path('admin-portal/access-attempts/', include('access_attempts.urls')),
    path('faculty-portal/', include('faculty_portal.urls')),
    path('notifications/', include('notifications.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
