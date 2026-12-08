from django.contrib.auth.models import Permission
from django.test import TestCase

from role_management.models import Role
from role_management.services import ensure_default_roles, get_role_content_type


class AccessAttemptsPermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_default_roles()
        cls.admin_role = Role.objects.get(code=Role.Code.ADMIN, is_default=True)
        cls.staff_role = Role.objects.get(code=Role.Code.STAFF, is_default=True)
        cls.access_attempts_permission = Permission.objects.get(
            content_type=get_role_content_type(),
            codename='access_attempts_module',
        )

    def test_admin_receives_access_attempts_permission(self):
        self.assertTrue(
            self.admin_role.group.permissions.filter(
                pk=self.access_attempts_permission.pk,
            ).exists()
        )

    def test_staff_does_not_receive_access_attempts_permission_by_default(self):
        self.assertFalse(
            self.staff_role.group.permissions.filter(
                pk=self.access_attempts_permission.pk,
            ).exists()
        )

    def test_permission_is_named_access_attempts(self):
        self.assertEqual(self.access_attempts_permission.name, 'Access Attempts')
