# (temporary) Public faculty self-registration for the initial iSubmit onboarding period.
import logging
import secrets
import string
import uuid

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from accounts.models import FacultyProfile
from audits.models import AuditEvent
from audits.services import record_audit_event
from programs.models import Program
from role_management.models import Role
from role_management.services import assign_user_permission_role
from submissions.models import ClassAssignment, SubmissionPeriod
from submissions.slots import sync_upload_slots
from user_management.forms import ClassAssignmentFormSet

logger = logging.getLogger(__name__)
User = get_user_model()


class FacultyRegistrationForm(forms.ModelForm):
    # (temporary) Keep this public form limited to Faculty fields; role and employee ID are server-managed.
    faculty_type = forms.ChoiceField(
        choices=FacultyProfile.FacultyType.choices,
        label='Faculty Type',
        required=True,
    )
    assigned_programs = forms.ModelMultipleChoiceField(
        queryset=Program.objects.none(),
        label='Assigned Programs',
        required=True,
        widget=forms.SelectMultiple(attrs={
            'class': 'registration-program-select',
            'size': 5,
        }),
    )
    website = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = User
        fields = ('first_name', 'middle_name', 'last_name', 'email')
        widgets = {
            'first_name': forms.TextInput(attrs={'autocomplete': 'given-name', 'placeholder': 'First name'}),
            'middle_name': forms.TextInput(attrs={'autocomplete': 'additional-name', 'placeholder': 'Middle name (optional)'}),
            'last_name': forms.TextInput(attrs={'autocomplete': 'family-name', 'placeholder': 'Last name'}),
            'email': forms.EmailInput(attrs={'autocomplete': 'email', 'placeholder': 'name@gmail.com or name@outlook.com'}),
        }
        labels = {
            'first_name': 'First Name',
            'middle_name': 'Middle Name',
            'last_name': 'Last Name',
            'email': 'Email Address',
        }
        help_texts = {
            'email': 'Use an email address you can access. Your generated login credentials will be sent there.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_programs'].queryset = Program.objects.order_by('program_name')

    def clean_first_name(self):
        return ' '.join(self.cleaned_data['first_name'].split()).upper()

    def clean_middle_name(self):
        return ' '.join(self.cleaned_data.get('middle_name', '').split()).upper()

    def clean_last_name(self):
        return ' '.join(self.cleaned_data['last_name'].split()).upper()

    def clean_email(self):
        # (temporary) Accept personal and institutional providers; credentials are delivered to this address.
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email

    def clean_website(self):
        # (temporary) Honeypot field used to reject basic automated submissions.
        value = self.cleaned_data.get('website', '').strip()
        if value:
            raise forms.ValidationError('The registration could not be processed.')
        return value


def _generate_temporary_employee_id():
    # (temporary) Replace this generated onboarding identifier with the official employee ID later.
    return f'TEMP-FAC-{uuid.uuid4().hex[:12].upper()}'


def _generate_temporary_password():
    # (temporary) Generate a strong one-time initial password; no password is collected in the form.
    alphabet = string.ascii_letters + string.digits + '!@#$%^&*()-_=+'
    required = [
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.digits),
        secrets.choice('!@#$%^&*()-_=+'),
    ]
    required.extend(secrets.choice(alphabet) for _ in range(20 - len(required)))
    secrets.SystemRandom().shuffle(required)
    return ''.join(required)


def _assignment_formset(request, target_user, allowed_programs):
    formset = ClassAssignmentFormSet(
        request.POST if request.method == 'POST' else None,
        instance=target_user,
        queryset=ClassAssignment.objects.none(),
        prefix='assignments',
        form_kwargs={'allowed_programs': allowed_programs},
    )

    # (temporary) A blank extra row is optional; server-side required validation still applies when a row is filled.
    empty_form = formset.empty_form
    for assignment_form in list(formset.forms) + [empty_form]:
        for field in assignment_form.fields.values():
            field.widget.attrs.pop('required', None)

    return formset, empty_form


@require_http_methods(['GET', 'POST'])
def faculty_registration_view(request):
    # (temporary) Fail closed unless public faculty registration is explicitly enabled in the environment.
    if not getattr(settings, 'FACULTY_SELF_REGISTRATION_ENABLED', False):
        raise Http404

    if request.user.is_authenticated:
        return redirect('root')

    faculty_role = Role.objects.filter(
        is_default=True,
        code=Role.Code.FACULTY,
    ).first()
    if faculty_role is None:
        logger.error('Faculty self-registration is enabled but the default Faculty role is missing.')
        raise ImproperlyConfigured('The default Faculty role has not been initialized.')

    target_user = User()
    form = FacultyRegistrationForm(request.POST or None)
    form_valid = form.is_valid() if request.method == 'POST' else False

    if request.method == 'POST' and form_valid:
        allowed_programs = form.cleaned_data['assigned_programs']
    elif request.method == 'POST':
        allowed_programs = form.fields['assigned_programs'].queryset.filter(
            pk__in=request.POST.getlist('assigned_programs')
        )
    else:
        allowed_programs = Program.objects.none()

    assignment_formset, empty_assignment_form = _assignment_formset(
        request,
        target_user,
        allowed_programs,
    )
    assignment_formset_valid = assignment_formset.is_valid() if request.method == 'POST' else False

    if request.method == 'POST' and form_valid and assignment_formset_valid:
        password = _generate_temporary_password()
        employee_id = _generate_temporary_employee_id()

        try:
            with transaction.atomic():
                user = form.save(commit=False)
                user.role = faculty_role
                user.employee_ID = employee_id
                user.is_active = True
                user.set_password(password)
                user.save()
                assign_user_permission_role(user, faculty_role)

                profile = FacultyProfile.objects.create(
                    user=user,
                    faculty_type=form.cleaned_data['faculty_type'],
                )
                profile.assigned_programs.set(form.cleaned_data['assigned_programs'])

                assignment_formset.instance = user
                assignment_formset.save()

                # Keep newly registered faculty aligned with the current active submission periods.
                for period in SubmissionPeriod.objects.filter(
                    status=SubmissionPeriod.ReqStatus.ACTIVE
                ):
                    sync_upload_slots(period)

                login_url = request.build_absolute_uri(reverse('accounts:login'))
                message = (
                    f'Hello {user.get_full_name()},\n\n'
                    'Your iSubmit Faculty account has been created successfully.\n\n'
                    f'Email Address: {user.email}\n'
                    f'Employee ID: {user.employee_ID}\n'
                    f'Temporary Password: {password}\n\n'
                    'Please sign in and change your temporary password as soon as possible. '
                    'Keep these credentials confidential.\n\n'
                    f'Sign in to iSubmit: {login_url}\n\n'
                    'Best regards,\niSubmit Administration'
                )
                html_message = render_to_string(
                    'accounts/emails/faculty_registration_created.html',
                    {
                        'full_name': user.get_full_name(),
                        'email': user.email,
                        'employee_id': user.employee_ID,
                        'temporary_password': password,
                        'login_url': login_url,
                    },
                )
                record_audit_event(
                    action=AuditEvent.Action.USER_CREATE,
                    description=f'{user.get_full_name()} registered a Faculty account through public self-registration.',
                    request=request,
                    actor=user,
                    target=user,
                    metadata={
                        'registration_method': 'faculty_self_registration',
                        'temporary_employee_id': True,
                    },
                )

                sent_count = send_mail(
                    subject='Your iSubmit Faculty Account',
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                    html_message=html_message,
                )
                if sent_count != 1:
                    raise RuntimeError('The email provider did not confirm the faculty credentials email.')

        except IntegrityError:
            form.add_error('email', 'An account with these details was just registered. Please sign in or contact an administrator.')
        except Exception:
            logger.exception('Faculty self-registration failed while creating the account or sending credentials.')
            form.add_error(
                None,
                'We could not complete registration or send your credentials. No account was created. Please try again later or contact the system administrator.',
            )
        else:
            messages.success(
                request,
                'Your Faculty account has been created. Your temporary login credentials have been sent to your email address.',
            )
            return redirect('accounts:login')

    context = {
        'form': form,
        'assignment_formset': assignment_formset,
        'empty_assignment_form': empty_assignment_form,
        'assignment_options_url': reverse('accounts:faculty_registration_options'),
    }
    return render(request, 'accounts/faculty_registration.html', context)


@require_GET
def faculty_registration_options_view(request):
    # (temporary) Public options endpoint is limited to programs submitted in the registration form.
    if not getattr(settings, 'FACULTY_SELF_REGISTRATION_ENABLED', False):
        raise Http404

    program_id = request.GET.get('program', '')
    assigned_program_ids = set(request.GET.getlist('assigned_programs'))
    if not program_id or program_id not in assigned_program_ids:
        return JsonResponse({'detail': 'Select a program from your assigned programs.'}, status=400)

    try:
        program = Program.objects.get(pk=program_id)
    except (Program.DoesNotExist, ValueError, TypeError):
        return JsonResponse({'detail': 'The selected program is unavailable.'}, status=404)

    academic_years = sorted(
        set(program.sections.values_list('academic_year', flat=True)),
        reverse=True,
    )
    academic_year = request.GET.get('academic_year', '')
    sections = []

    if academic_year in academic_years:
        sections = [
            {
                'value': str(section.pk),
                'label': f'Year {section.year_level} - Section {section.section}',
            }
            for section in program.sections.filter(
                academic_year=academic_year
            ).order_by('year_level', 'section')
        ]

    courses = [
        {'value': str(course.pk), 'label': f'{course.code} - {course.title}'}
        for course in program.courses.order_by('code')
    ]

    return JsonResponse({
        'academic_years': [{'value': year, 'label': f'A.Y. {year}'} for year in academic_years],
        'sections': sections,
        'courses': courses,
    })
