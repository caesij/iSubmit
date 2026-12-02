from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase

from accounts.models import User
from admin_staff_portal.views.core.dashboard_views import (
    _get_current_active_period,
    _has_selected_superuser_dashboard,
)
from submissions.models import SubmissionPeriod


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


class CurrentActivePeriodTests(TestCase):
    def test_selects_the_most_recently_created_active_period(self):
        earlier_period = SubmissionPeriod.objects.create(
            academic_year='2025-2026',
            semester=SubmissionPeriod.Semester.FIRST_SEM,
            deadline='2026-01-01T00:00:00Z',
        )
        current_period = SubmissionPeriod.objects.create(
            academic_year='2025-2026',
            semester=SubmissionPeriod.Semester.SECOND_SEM,
            deadline='2026-06-01T00:00:00Z',
        )
        SubmissionPeriod.objects.create(
            academic_year='2024-2025',
            semester=SubmissionPeriod.Semester.SUMMER,
            deadline='2025-08-01T00:00:00Z',
            status=SubmissionPeriod.ReqStatus.INACTIVE,
        )

        self.assertNotEqual(earlier_period.pk, current_period.pk)
        self.assertEqual(_get_current_active_period(), current_period)
