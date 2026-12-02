# (temporary) Regression tests for the Faculty self-registration onboarding feature.
from unittest.mock import patch

from django.contrib.auth.models import Group
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.faculty_registration import FacultyRegistrationForm
from accounts.models import FacultyProfile, User
from programs.models import Program, ProgramCourse, ProgramSection
from role_management.models import Role
from submissions.models import ClassAssignment, Course


@override_settings(
    FACULTY_SELF_REGISTRATION_ENABLED=True,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    DEFAULT_FROM_EMAIL='noreply@example.test',
)
class FacultyRegistrationTests(TestCase):
    def setUp(self):
        faculty_group = Group.objects.create(name='Faculty')
        self.faculty_role = Role.objects.create(
            group=faculty_group,
            code=Role.Code.FACULTY,
            is_default=True,
        )

        self.program = Program.objects.create(
            program_name='Bachelor of Science in Information Technology',
            short_name='BSIT',
            duration_years=4,
        )
        self.course = Course.objects.create(code='IT101', title='Introduction to Computing')
        ProgramCourse.objects.create(program=self.program, course=self.course)
        self.section = ProgramSection.objects.create(
            program=self.program,
            academic_year='2026-2027',
            year_level=1,
            section=1,
        )

    def registration_data(self, **overrides):
        data = {
            'first_name': 'Ada',
            'middle_name': '',
            'last_name': 'Lovelace',
            'email': 'ada@example.test',
            'faculty_type': FacultyProfile.FacultyType.FULL_TIME,
            'assigned_programs': [str(self.program.pk)],
            'website': '',
            'assignments-TOTAL_FORMS': '1',
            'assignments-INITIAL_FORMS': '0',
            'assignments-MIN_NUM_FORMS': '0',
            'assignments-MAX_NUM_FORMS': '1000',
        }
        data.update(overrides)
        return data

    def test_login_page_shows_temporary_faculty_registration_link_when_enabled(self):
        response = self.client.get(reverse('accounts:login'))

        self.assertContains(response, 'Register as Faculty')
        self.assertContains(response, reverse('accounts:faculty_register'))

    def test_registration_form_excludes_employee_id_and_role(self):
        form = FacultyRegistrationForm()

        self.assertNotIn('employee_ID', form.fields)
        self.assertNotIn('role', form.fields)
        self.assertNotIn('password', form.fields)
        self.assertIn('assigned_programs', form.fields)
        self.assertIn('faculty_type', form.fields)

    def test_registration_creates_faculty_and_emails_generated_credentials(self):
        response = self.client.post(
            reverse('accounts:faculty_register'),
            self.registration_data(role='unexpected-admin-role'),
        )

        self.assertRedirects(response, reverse('accounts:login'))
        user = User.objects.get(email='ada@example.test')
        self.assertEqual(user.role_id, self.faculty_role.pk)
        self.assertTrue(user.is_active)
        self.assertTrue(user.employee_ID.startswith('TEMP-FAC-'))
        self.assertTrue(user.employee_ID)
        self.assertTrue(user.has_usable_password())

        profile = FacultyProfile.objects.get(user=user)
        self.assertEqual(profile.faculty_type, FacultyProfile.FacultyType.FULL_TIME)
        self.assertEqual(list(profile.assigned_programs.all()), [self.program])

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['ada@example.test'])
        self.assertIn(user.employee_ID, mail.outbox[0].body)
        self.assertIn('Temporary Password:', mail.outbox[0].body)
        password = mail.outbox[0].body.split('Temporary Password:', 1)[1].strip().splitlines()[0]
        self.assertTrue(user.check_password(password))

    def test_registration_saves_multiple_assigned_programs(self):
        second_program = Program.objects.create(
            program_name='Bachelor of Science in Business Administration',
            short_name='BSBA',
            duration_years=4,
        )

        response = self.client.post(
            reverse('accounts:faculty_register'),
            self.registration_data(assigned_programs=[
                str(self.program.pk),
                str(second_program.pk),
            ]),
        )

        self.assertRedirects(response, reverse('accounts:login'))
        user = User.objects.get(email='ada@example.test')
        profile = FacultyProfile.objects.get(user=user)
        self.assertSetEqual(
            set(profile.assigned_programs.values_list('pk', flat=True)),
            {self.program.pk, second_program.pk},
        )

    def test_registration_saves_selected_teaching_assignments(self):
        data = self.registration_data(**{
            'assignments-0-program': str(self.program.pk),
            'assignments-0-academic_year': '2026-2027',
            'assignments-0-semester': 'FIRST_SEM',
            'assignments-0-program_section': str(self.section.pk),
            'assignments-0-course': str(self.course.pk),
        })

        response = self.client.post(reverse('accounts:faculty_register'), data)

        self.assertRedirects(response, reverse('accounts:login'))
        user = User.objects.get(email='ada@example.test')
        assignment = ClassAssignment.objects.get(faculty=user)
        self.assertEqual(assignment.program, self.program)
        self.assertEqual(assignment.course, self.course)
        self.assertEqual(assignment.academic_year, '2026-2027')
        self.assertEqual(assignment.year_level, 1)
        self.assertEqual(assignment.section, '1')

    @patch('accounts.faculty_registration.send_mail', side_effect=RuntimeError('Email provider unavailable'))
    def test_email_failure_rolls_back_account_creation(self, send_mail_mock):
        response = self.client.post(
            reverse('accounts:faculty_register'),
            self.registration_data(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'We could not complete registration or send your credentials')
        self.assertFalse(User.objects.filter(email='ada@example.test').exists())
        self.assertFalse(FacultyProfile.objects.exists())
        self.assertFalse(ClassAssignment.objects.exists())
        send_mail_mock.assert_called_once()

    def test_personal_email_providers_are_accepted_and_receive_credentials(self):
        for email in ('ada@gmail.com', 'ada@outlook.com'):
            with self.subTest(email=email):
                response = self.client.post(
                    reverse('accounts:faculty_register'),
                    self.registration_data(email=email),
                )

                self.assertRedirects(response, reverse('accounts:login'))
                user = User.objects.get(email=email)
                self.assertTrue(user.employee_ID.startswith('TEMP-FAC-'))
                self.assertTrue(user.has_usable_password())
                self.assertEqual(mail.outbox[-1].to, [email])
                self.assertIn('Temporary Password:', mail.outbox[-1].body)

    def test_existing_email_cannot_register_again(self):
        User.objects.create_user(
            email='ada@example.test',
            password='ExistingPassword123!',
            first_name='Existing',
            middle_name='',
            last_name='Faculty',
            employee_ID='EXISTING-001',
            role=self.faculty_role,
        )

        response = self.client.post(
            reverse('accounts:faculty_register'),
            self.registration_data(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'An account with this email address already exists.')
        self.assertEqual(User.objects.filter(email__iexact='ada@example.test').count(), 1)
        self.assertEqual(len(mail.outbox), 0)

    def test_assignment_options_only_return_for_a_selected_program(self):
        url = reverse('accounts:faculty_registration_options')
        denied = self.client.get(url, {'program': self.program.pk})
        allowed = self.client.get(url, {
            'program': self.program.pk,
            'assigned_programs': [self.program.pk],
        })

        self.assertEqual(denied.status_code, 400)
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.json()['courses'][0]['value'], str(self.course.pk))

    @override_settings(FACULTY_SELF_REGISTRATION_ENABLED=False)
    def test_registration_is_unavailable_when_feature_flag_is_disabled(self):
        response = self.client.get(reverse('accounts:faculty_register'))
        self.assertEqual(response.status_code, 404)
