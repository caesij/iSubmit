from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import get_user_model

User = get_user_model()


class CustomLoginForm(AuthenticationForm):
    username = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={'placeholder': 'Enter your email'})
    )
    
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={'placeholder': 'Enter your password'})
    )

    def confirm_login_allowed(self, user):
        if user.is_locked_out:
            raise forms.ValidationError(
                'Your account is temporarily locked after several unsuccessful sign-in attempts. '
                'Please contact an administrator for help.',
                code='locked_out',
            )
            
        if not user.is_active:
            raise forms.ValidationError(
                    'Your account is currently inactive. '
                    'Please contact an administrator for help.',
                    code='inactive',
            )
            
class FacultyProfileForm(forms.ModelForm):
    remove_profile_picture = forms.BooleanField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = User
        fields = ['first_name', 'middle_name', 'last_name', 'email', 'profile_picture']

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        query = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            query = query.exclude(pk=self.instance.pk)
        if query.exists():
            raise forms.ValidationError('This email address is already in use.')
        return email

    def clean_profile_picture(self):
        photo = self.cleaned_data.get('profile_picture')
        if photo and hasattr(photo, 'size'):
            if photo.size > 10 * 1024 * 1024:
                raise forms.ValidationError('Please choose an image smaller than 10 MB.')
        return photo

class AdminStaffProfileForm(forms.ModelForm):
    remove_profile_picture = forms.BooleanField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = User
        fields = ['first_name', 'middle_name', 'last_name', 'email', 'profile_picture']

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        query = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            query = query.exclude(pk=self.instance.pk)
        if query.exists():
            raise forms.ValidationError('This email address is already in use.')
        return email

    def clean_profile_picture(self):
        photo = self.cleaned_data.get('profile_picture')
        if photo and hasattr(photo, 'size'):
            if photo.size > 2 * 1024 * 1024:
                raise forms.ValidationError('Please choose an image smaller than 2 MB.')
        return photo
    
class PreferencesForm(forms.ModelForm):
    DASHBOARD_PERMISSION_CHOICES = (
        (User.DashboardChoice.MANAGEMENT, 'accounts.access_admin_dashboard'),
        (User.DashboardChoice.REVIEWER, 'accounts.access_staff_dashboard'),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance.is_superuser:
            available_dashboards = [
                dashboard for dashboard, _ in self.DASHBOARD_PERMISSION_CHOICES
            ]
        else:
            available_dashboards = [
                dashboard
                for dashboard, permission in self.DASHBOARD_PERMISSION_CHOICES
                if self.instance.has_perm(permission)
            ]

        if not available_dashboards:
            self.fields.pop('preferred_dashboard', None)
            return

        dashboard_labels = dict(User.DashboardChoice.choices)
        self.fields['preferred_dashboard'].choices = [
            (dashboard, dashboard_labels[dashboard])
            for dashboard in available_dashboards
        ]

        if self.instance.preferred_dashboard not in available_dashboards:
            self.initial['preferred_dashboard'] = available_dashboards[0]

    class Meta:
        model = User
        fields = ['timezone', 'date_format', 'time_format', 'preferred_dashboard']
        widgets = {
            'timezone': forms.Select(choices=[
                ('Asia/Manila', '(GMT +08:00) Manila, Philippines'),
                ('UTC', '(GMT +00:00) UTC'),
            ]),
        }
