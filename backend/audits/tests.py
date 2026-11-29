from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import RequestFactory, TestCase

from audits.models import AuditEvent
from audits.services import record_audit_event
from role_management.models import Role
from role_management.services import ensure_default_roles, get_role_content_type

User = get_user_model()


class AuditPermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_default_roles()
        cls.admin_role = Role.objects.get(code=Role.Code.ADMIN, is_default=True)
        cls.staff_role = Role.objects.get(code=Role.Code.STAFF, is_default=True)
        cls.audit_permission = Permission.objects.get(
            content_type=get_role_content_type(),
            codename='access_audit_trail',
        )

        # Simulate a pre-existing customized Admin group and ensure setup remains additive.
        cls.custom_permission = Permission.objects.create(
            content_type=get_role_content_type(),
            codename='test_keep_custom_audit_permission',
            name='Keep this custom permission',
        )
        cls.admin_role.group.permissions.add(cls.custom_permission)
        cls.staff_role.group.permissions.remove(cls.audit_permission)
        ensure_default_roles()

    def test_admin_receives_audit_permission_without_losing_custom_permissions(self):
        self.assertTrue(
            self.admin_role.group.permissions.filter(pk=self.audit_permission.pk).exists()
        )
        self.assertTrue(
            self.admin_role.group.permissions.filter(pk=self.custom_permission.pk).exists()
        )

    def test_staff_does_not_receive_audit_permission_by_default(self):
        self.assertFalse(
            self.staff_role.group.permissions.filter(pk=self.audit_permission.pk).exists()
        )


class AuditEventServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_default_roles()
        cls.admin_role = Role.objects.get(code=Role.Code.ADMIN, is_default=True)
        cls.actor = User.objects.create_user(
            email='audit-admin@example.com',
            password='Not-a-real-password-123!',
            role=cls.admin_role,
            first_name='Audit',
            middle_name='',
            last_name='Administrator',
            employee_ID='AUDIT-001',
        )

    def test_record_audit_event_captures_actor_and_request_context(self):
        request = RequestFactory().post('/admin-portal/users/')
        request.user = self.actor
        request.META['REMOTE_ADDR'] = '192.0.2.12'
        request.META['HTTP_USER_AGENT'] = 'Audit test browser'

        event = record_audit_event(
            action=AuditEvent.Action.USER_CREATE,
            description='Created a test account.',
            request=request,
            target=self.actor,
            metadata={'source': 'test'},
        )

        self.assertEqual(event.actor, self.actor)
        self.assertEqual(event.actor_name, 'Audit Administrator')
        self.assertEqual(event.target_type, 'accounts.user')
        self.assertEqual(event.target_id, str(self.actor.pk))
        self.assertEqual(event.ip_address, '192.0.2.12')
        self.assertEqual(event.user_agent, 'Audit test browser')
        self.assertEqual(event.metadata, {'source': 'test'})
