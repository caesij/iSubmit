from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from accounts.models import User
from core.global_search import _navigation_results, dashboard_url_for


class DashboardSearchSelectionTests(SimpleTestCase):
    def test_superuser_global_search_uses_only_the_selected_dashboard(self):
        user = SimpleNamespace(
            is_superuser=True,
            preferred_dashboard=User.DashboardChoice.REVIEWER,
        )

        self.assertEqual(
            dashboard_url_for(user),
            'admin_staff_portal:reviewer_dashboard',
        )

    def test_regular_staff_global_search_keeps_existing_permission_selection(self):
        user = SimpleNamespace(
            is_superuser=False,
            _meta=SimpleNamespace(app_label='accounts'),
            has_perm=lambda permission: permission == 'accounts.access_staff_dashboard',
        )

        self.assertEqual(
            dashboard_url_for(user),
            'admin_staff_portal:reviewer_dashboard',
        )

    def test_regular_admin_global_search_uses_selected_default_when_permitted(self):
        user = SimpleNamespace(
            is_superuser=False,
            preferred_dashboard=User.DashboardChoice.REVIEWER,
            _meta=SimpleNamespace(app_label='accounts'),
            has_perm=lambda permission: permission in {
                'accounts.access_admin_dashboard',
                'accounts.access_staff_dashboard',
            },
        )

        self.assertEqual(
            dashboard_url_for(user),
            'admin_staff_portal:reviewer_dashboard',
        )


class AccountSecurityGlobalSearchTests(SimpleTestCase):
    def _search_user(self, *, is_faculty):
        permitted_codename = 'accounts.access_account_security'
        return SimpleNamespace(
            is_superuser=False,
            is_faculty=is_faculty,
            preferred_dashboard=None,
            _meta=SimpleNamespace(app_label='accounts'),
            has_perm=lambda permission: permission == permitted_codename,
        )

    def _search(self, user, query):
        with patch(
            'core.global_search.reverse',
            side_effect=lambda route: f'/{route.replace(":", "/")}/',
        ):
            return _navigation_results(user, query)

    def test_admin_can_search_change_password_and_login_activity(self):
        user = self._search_user(is_faculty=False)

        change_password = self._search(user, 'change password')
        login_activity = self._search(user, 'login activity')

        self.assertEqual(len(change_password), 1)
        self.assertEqual(change_password[0]['label'], 'Change Password')
        self.assertEqual(
            change_password[0]['url'],
            '/admin_staff_portal/account_and_security/#change-password',
        )
        self.assertEqual(len(login_activity), 1)
        self.assertEqual(login_activity[0]['label'], 'Login Activity')
        self.assertEqual(
            login_activity[0]['url'],
            '/admin_staff_portal/account_and_security/#login-activity',
        )

    def test_faculty_can_search_change_password_and_login_activity(self):
        user = self._search_user(is_faculty=True)

        change_password = self._search(user, 'change password')
        login_activity = self._search(user, 'login activity')

        self.assertEqual(len(change_password), 1)
        self.assertEqual(change_password[0]['label'], 'Change Password')
        self.assertEqual(
            change_password[0]['url'],
            '/faculty_portal/account_and_security/#change-password',
        )
        self.assertEqual(len(login_activity), 1)
        self.assertEqual(login_activity[0]['label'], 'Login Activity')
        self.assertEqual(
            login_activity[0]['url'],
            '/faculty_portal/account_and_security/#login-activity',
        )

    def test_account_security_search_results_require_account_security_permission(self):
        user = self._search_user(is_faculty=False)
        user.has_perm = lambda permission: False

        self.assertEqual(self._search(user, 'change password'), [])
        self.assertEqual(self._search(user, 'login activity'), [])
