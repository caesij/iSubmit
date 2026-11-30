from types import SimpleNamespace

from django.test import SimpleTestCase

from accounts.models import User
from core.global_search import dashboard_url_for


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
