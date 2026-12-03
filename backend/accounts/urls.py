from django.urls import path
from django.contrib.auth import views as auth_views
from accounts import views
# (temporary) Faculty self-registration endpoints.
from accounts.faculty_registration import faculty_registration_view, faculty_registration_options_view

app_name = 'accounts'

urlpatterns = [
    # Authentication URLs
    path('login/', views.login_view, name='login'),
    # (temporary) Public Faculty registration is controlled by FACULTY_SELF_REGISTRATION_ENABLED.
    path('register/', faculty_registration_view, name='faculty_register'),
    path('register/assignment-options/', faculty_registration_options_view, name='faculty_registration_options'),
    path('login/success/', views.login_success_view, name='login_success'),
    path('logout/', views.logout_view, name='logout'),
    path('security/sessions/<int:record_id>/revoke/', views.revoke_session_view, name='revoke_session'),
    path('security/sessions/revoke-others/', views.revoke_other_sessions_view, name='revoke_other_sessions'),
    path('security/sessions/revoke-selected/', views.revoke_selected_sessions_view, name='revoke_selected_sessions'),
    path('security/password-requirements/', views.password_requirements_check_view, name='password_requirements_check'),

    # Password Reset URLs
    path('reset_password/',
        auth_views.PasswordResetView.as_view(
            template_name='accounts/pass_reset/password_reset_form.html',
            email_template_name='accounts/pass_reset/password_reset_email.txt',
            html_email_template_name='accounts/pass_reset/password_reset_email.html',
            success_url='/auth/reset_password_sent/',
        ), 
        name='reset_password',
    ),
    
    path('reset_password_sent/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='accounts/pass_reset/password_reset_done.html'
        ), 
        name='password_reset_done',
    ),
    
    path('reset_/<uidb64>/<token>',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='accounts/pass_reset/password_reset_confirm.html',
            success_url='/auth/reset_password_complete/',
        ), 
        name='password_reset_confirm',
    ),
    
    path('reset_password_complete/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='accounts/pass_reset/password_reset_complete.html'
        ), 
        name='password_reset_complete',
    ),
]
