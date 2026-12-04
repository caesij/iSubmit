from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError

from django.contrib.auth.password_validation import (
    CommonPasswordValidator,
    MinimumLengthValidator,
    NumericPasswordValidator,
    UserAttributeSimilarityValidator,
)

User = get_user_model()


class AccountPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['old_password'].widget.attrs.update({
            'autocomplete': 'current-password',
            'placeholder': 'Enter your current password',
        })
        self.fields['new_password1'].widget.attrs.update({
            'autocomplete': 'new-password',
            'placeholder': 'Enter a new password',
        })
        self.fields['new_password2'].widget.attrs.update({
            'autocomplete': 'new-password',
            'placeholder': 'Confirm your new password',
        })
        self.password_requirement_rules = self.get_password_requirement_rules()
        self.password_requirements = [rule['label'] for rule in self.password_requirement_rules]

    @staticmethod
    def get_password_requirement_key(validator):
        if isinstance(validator, MinimumLengthValidator):
            return 'minimum-length'
        if isinstance(validator, UserAttributeSimilarityValidator):
            return 'account-similarity'
        if isinstance(validator, CommonPasswordValidator):
            return 'common-password'
        if isinstance(validator, NumericPasswordValidator):
            return 'numeric-only'
        return 'additional-security'

    @classmethod
    def get_required_minimum_length(cls):
        configured_lengths = [
            validator.min_length
            for validator in password_validation.get_default_password_validators()
            if isinstance(validator, MinimumLengthValidator)
        ]
        return max([8, *configured_lengths])

    @classmethod
    def get_required_password_checks(cls, password):
        if password is None:
            password = ''

        return {
            'minimum-length': len(password) >= cls.get_required_minimum_length(),
            'uppercase-letter': any(character.isupper() for character in password),
            'lowercase-letter': any(character.islower() for character in password),
            'number': any(character.isdigit() for character in password),
            'special-character': any(
                not character.isalnum() and not character.isspace()
                for character in password
            ),
        }

    @classmethod
    def get_password_requirement_rules(cls):
        validators = password_validation.get_default_password_validators()
        minimum_length = cls.get_required_minimum_length()
        rules = [
            {'key': 'minimum-length', 'label': f'Use at least {minimum_length} characters.'},
            {'key': 'uppercase-letter', 'label': 'Include at least one uppercase letter.'},
            {'key': 'lowercase-letter', 'label': 'Include at least one lowercase letter.'},
            {'key': 'number', 'label': 'Include at least one number.'},
            {
                'key': 'special-character',
                'label': 'Include at least one special character (for example, !, @, #, or $).',
            },
        ]

        for validator in validators:
            if isinstance(validator, MinimumLengthValidator):
                continue
            elif isinstance(validator, UserAttributeSimilarityValidator):
                label = 'Avoid passwords that are too similar to your name, email, or account details.'
            elif isinstance(validator, CommonPasswordValidator):
                label = 'Do not use a commonly used password.'
            elif isinstance(validator, NumericPasswordValidator):
                label = 'Include more than numbers only.'
            else:
                label = 'Meet the site’s additional password security requirements.'

            rules.append({'key': cls.get_password_requirement_key(validator), 'label': label})

        return rules

    @classmethod
    def get_password_requirement_status(cls, password, user):
        if not password:
            return {}

        status = {}
        for validator in password_validation.get_default_password_validators():
            key = cls.get_password_requirement_key(validator)
            status.setdefault(key, True)
            try:
                validator.validate(password, user)
            except ValidationError:
                status[key] = False

        status.update(cls.get_required_password_checks(password))
        return status

    def clean_new_password1(self):
        password = self.cleaned_data.get('new_password1')
        if password:
            password_validation.validate_password(password, self.user)

            failed_checks = [
                key for key, passed in self.get_required_password_checks(password).items()
                if not passed
            ]
            if failed_checks:
                labels = {
                    'minimum-length': 'This password must contain at least eight characters.',
                    'uppercase-letter': 'This password must contain at least one uppercase letter.',
                    'lowercase-letter': 'This password must contain at least one lowercase letter.',
                    'number': 'This password must contain at least one number.',
                    'special-character': 'This password must contain at least one special character.',
                }
                raise ValidationError([labels[key] for key in failed_checks])
        return password

    def clean_new_password2(self):
        password1 = self.cleaned_data.get('new_password1')
        password2 = self.cleaned_data.get('new_password2')

        if password1 and password2 and password1 != password2:
            raise ValidationError(
                self.error_messages['password_mismatch'],
                code='password_mismatch',
            )

        return password2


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
