from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required

from accounts.decorators import access_required
from accounts.utils import get_or_create_preferences

from accounts.forms import AccountPasswordChangeForm, PreferencesForm
from notifications.models import NotificationPreference
from accounts.security import get_login_activity

TEMPLATE_DIR = 'faculty_portal/general/settings_module'

@access_required('access_preferences')
@require_http_methods(['GET', 'POST'])
def preferences_view(request):
    if request.method == 'POST':
        form = PreferencesForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Preferences updated successfully.')
            return redirect('faculty_portal:preferences')
        else:
            messages.error(request, 'We could not save your preferences. Please review the highlighted fields.')
    else:
        form = PreferencesForm(instance=request.user)

    context = {'form': form}
    
    return render(
        request,
        f'{TEMPLATE_DIR}/preferences.html',
        context
    )

@login_required
@require_http_methods(['GET', 'POST'])
def notification_settings_view(request):
    preferences = get_or_create_preferences(request.user)

    if request.method == 'POST':
        for pref in preferences:
            pref.enabled = pref.notification_type in request.POST
        NotificationPreference.objects.bulk_update(preferences, ['enabled'])
        messages.success(request, 'Notification settings updated.')
        return redirect('faculty_portal:notification_settings')

    context = {'preferences': preferences}
    
    return render(
        request,
        f'{TEMPLATE_DIR}/notification_settings.html',
        context
    )

@login_required
@require_http_methods(['GET', 'POST'])
def notification_channel_view(request):
    preferences = get_or_create_preferences(request.user)

    if request.method == 'POST':
        for pref in preferences:
            pref.email_enabled = f'email_{pref.notification_type}' in request.POST
            pref.system_enabled = f'system_{pref.notification_type}' in request.POST
        NotificationPreference.objects.bulk_update(preferences, ['email_enabled', 'system_enabled'])
        messages.success(request, 'Notification channels updated.')
        return redirect('faculty_portal:notification_channel')

    context = {'preferences': preferences}
    
    return render(
        request,
        f'{TEMPLATE_DIR}/notification_channel.html',
        context
    )

@access_required('access_account_security')
@require_http_methods(['GET', 'POST'])
def account_and_security_view(request):
    if request.method == 'POST':
        form = AccountPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Your password was successfully updated!')
            return redirect('faculty_portal:account_and_security')
        # Validation errors are rendered beside their fields; password-policy
        # failures are shown in the floating requirements panel. Avoid a duplicate
        # global error toast here.
    else:
        form = AccountPasswordChangeForm(request.user)
        
    context = {
        'form': form,
        'login_activity': get_login_activity(
            request.user,
            request.session.session_key
        )
    }

    return render(request, f'{TEMPLATE_DIR}/account_security.html', context)
