from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.http import HttpResponseRedirect
from django.test import RequestFactory, SimpleTestCase
from django.urls import reverse

from accounts.forms import PreferencesForm
from accounts.models import User
from accounts.views import login_success_view, redirect_user_by_role


class LoginSuccessTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get('/auth/login/success/')
        self.request.user = SimpleNamespace(
            is_authenticated=True,
            role=SimpleNamespace(code='STAFF', get_code_display=lambda: 'Staff'),
        )
        self.request.session = {'show_login_success': True}

    @patch('accounts.views.render')
    @patch('accounts.views.redirect_user_by_role')
    def test_success_uses_permission_destination_and_consumes_marker(self, route, render):
        route.return_value = HttpResponseRedirect('/staff/dashboard/')
        render.return_value = HttpResponseRedirect('/rendered/')
        response = login_success_view(self.request)
        context = render.call_args.args[2]
        self.assertEqual(context['destination_url'], '/staff/dashboard/')
        self.assertEqual(context['role_name'], 'Staff')
        self.assertNotIn('show_login_success', self.request.session)
        self.assertIn('no-store', response['Cache-Control'])

    @patch('accounts.views.redirect_user_by_role')
    def test_revisit_skips_success(self, route):
        self.request.session.clear()
        route.return_value = HttpResponseRedirect('/workspace/')
        self.assertEqual(login_success_view(self.request).url, '/workspace/')

    def test_anonymous_user_must_sign_in(self):
        self.request.user.is_authenticated = False
        self.assertEqual(login_success_view(self.request).status_code, 302)
        self.assertIn(reverse('accounts:login'), login_success_view(self.request).url)

    def test_faculty_dashboard_permission_routes_correctly(self):
        user = Mock()
        user.is_superuser = False
        user.role.is_faculty_role = True
        user.has_perm.side_effect = lambda permission: permission == 'accounts.access_faculty_dashboard'
        self.assertEqual(redirect_user_by_role(user).url, reverse('faculty_portal:dashboard'))


class SuperuserDashboardPreferenceTests(SimpleTestCase):
    def _superuser(self, preferred_dashboard):
        return SimpleNamespace(
            is_superuser=True,
            preferred_dashboard=preferred_dashboard,
            role=SimpleNamespace(code='ADMIN', is_faculty_role=False),
            has_perm=lambda permission: True,
        )

    def test_superuser_redirects_to_management_dashboard_when_selected(self):
        user = self._superuser(User.DashboardChoice.MANAGEMENT)

        self.assertEqual(
            redirect_user_by_role(user).url,
            reverse('admin_staff_portal:admin_dashboard'),
        )

    def test_superuser_redirects_to_reviewer_dashboard_when_selected(self):
        user = self._superuser(User.DashboardChoice.REVIEWER)

        self.assertEqual(
            redirect_user_by_role(user).url,
            reverse('admin_staff_portal:staff_dashboard'),
        )

    def test_superuser_can_choose_either_dashboard(self):
        superuser_form = PreferencesForm(instance=User(is_superuser=True))

        self.assertEqual(
            list(superuser_form.fields['preferred_dashboard'].choices),
            [
                (User.DashboardChoice.MANAGEMENT, 'Management Dashboard'),
                (User.DashboardChoice.REVIEWER, 'Reviewer Dashboard'),
            ],
        )

    def test_admin_staff_preference_only_offers_granted_dashboards(self):
        user = User(is_superuser=False)
        user.has_perm = lambda permission: permission in {
            'accounts.access_admin_dashboard',
            'accounts.access_staff_dashboard',
        }
        form = PreferencesForm(instance=user)

        self.assertEqual(
            list(form.fields['preferred_dashboard'].choices),
            [
                (User.DashboardChoice.MANAGEMENT, 'Management Dashboard'),
                (User.DashboardChoice.REVIEWER, 'Reviewer Dashboard'),
            ],
        )

    def test_admin_staff_without_dashboard_permission_do_not_see_selector(self):
        user = User(is_superuser=False)
        user.has_perm = lambda permission: False

        form = PreferencesForm(instance=user)
        self.assertNotIn('preferred_dashboard', form.fields)

    def test_staff_preference_falls_back_to_its_granted_dashboard(self):
        user = User(
            is_superuser=False,
            preferred_dashboard=User.DashboardChoice.MANAGEMENT,
        )
        user.has_perm = lambda permission: permission == 'accounts.access_staff_dashboard'

        form = PreferencesForm(instance=user)

        self.assertEqual(
            list(form.fields['preferred_dashboard'].choices),
            [(User.DashboardChoice.REVIEWER, 'Reviewer Dashboard')],
        )
        self.assertEqual(
            form.initial['preferred_dashboard'],
            User.DashboardChoice.REVIEWER,
        )

    def test_regular_admin_or_staff_redirects_to_selected_dashboard_if_permitted(self):
        user = SimpleNamespace(
            is_superuser=False,
            preferred_dashboard=User.DashboardChoice.REVIEWER,
            role=SimpleNamespace(code='ADMIN', is_faculty_role=False),
            has_perm=lambda permission: permission in {
                'accounts.access_admin_dashboard',
                'accounts.access_staff_dashboard',
            },
        )

        self.assertEqual(
            redirect_user_by_role(user).url,
            reverse('admin_staff_portal:staff_dashboard'),
        )

    def test_regular_staff_dashboard_order_remains_role_based(self):
        user = SimpleNamespace(
            is_superuser=False,
            role=SimpleNamespace(code='STAFF', is_faculty_role=False),
            has_perm=lambda permission: permission == 'accounts.access_staff_dashboard',
        )

        self.assertEqual(
            redirect_user_by_role(user).url,
            reverse('admin_staff_portal:staff_dashboard'),
        )
