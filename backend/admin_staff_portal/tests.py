from types import SimpleNamespace

from django.test import SimpleTestCase

from accounts.models import User
from admin_staff_portal.views.core.dashboard_views import _has_selected_superuser_dashboard


class SuperuserDashboardAccessTests(SimpleTestCase):
    def test_superuser_can_access_only_the_selected_dashboard(self):
        user = SimpleNamespace(
            is_superuser=True,
            preferred_dashboard=User.DashboardChoice.MANAGEMENT,
        )

        self.assertTrue(
            _has_selected_superuser_dashboard(user, User.DashboardChoice.MANAGEMENT)
        )
        self.assertFalse(
            _has_selected_superuser_dashboard(user, User.DashboardChoice.REVIEWER)
        )

    def test_regular_accounts_keep_permission_based_dashboard_access(self):
        user = SimpleNamespace(is_superuser=False)

        self.assertTrue(
            _has_selected_superuser_dashboard(user, User.DashboardChoice.MANAGEMENT)
        )
        self.assertTrue(
            _has_selected_superuser_dashboard(user, User.DashboardChoice.REVIEWER)
        )
