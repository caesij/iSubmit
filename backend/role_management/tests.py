from contextlib import ExitStack, nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import RequestFactory, SimpleTestCase

from role_management import views
from role_management.permissions import ADMIN_DEFAULT_PERMISSION_CODES, DEFAULT_ROLE_PERMISSIONS
from role_management.services import get_permission_pages_for_role


class CombinedPermissionSaveTests(SimpleTestCase):
    def test_access_changes_save_with_permissions_only_when_included(self):
        for included, faculty in [(True, False), (False, False), (True, True)]:
            with self.subTest(included=included, faculty=faculty), ExitStack() as stack:
                role = SimpleNamespace(pk=7, group=Mock(pk=8, name='Reviewer'), is_faculty_role=faculty)
                data = {'action': 'save_permissions', 'role_id': '7', 'can_add_9': 'on'}
                if included:
                    data['include_user_management_access'] = '1'
                request = RequestFactory().post('/roles/', data)
                request.user = SimpleNamespace(is_authenticated=True, is_superuser=True)
                for name in ['ensure_role_permissions', 'ensure_default_user_management_rules']:
                    stack.enter_context(patch.object(views, name))
                roles = stack.enter_context(patch.object(views.Role.objects, 'filter'))
                roles.return_value.values_list.return_value = list(views.ROLE_GROUP_NAMES)
                stack.enter_context(patch.object(views, '_get_selected_role', return_value=role))
                stack.enter_context(patch.object(views, 'normalize_role_permissions', return_value=set()))
                stack.enter_context(patch.object(views, 'get_role_content_type', return_value=SimpleNamespace(pk=1)))
                stack.enter_context(patch.object(views.Permission.objects, 'filter'))
                stack.enter_context(patch.object(views.Group.permissions.through.objects, 'filter'))
                stack.enter_context(patch.object(views.transaction, 'atomic', side_effect=nullcontext))
                stack.enter_context(patch.object(views.messages, 'success'))
                stack.enter_context(patch.object(views, 'get_user_management_target_roles', return_value=[SimpleNamespace(pk=9)]))
                save = stack.enter_context(patch.object(views.RoleUserManagementRule.objects, 'update_or_create'))
                audit_event = stack.enter_context(patch.object(views, 'record_audit_event'))
                self.assertEqual(views.role_management_view(request).status_code, 302)
                audit_event.assert_called_once()
                if included and not faculty:
                    self.assertEqual(save.call_args.kwargs['defaults'], {
                        'can_add': True, 'can_edit': False,
                        'can_change_status': False, 'can_unlock': False,
                    })
                else:
                    save.assert_not_called()


class DashboardPermissionAvailabilityTests(SimpleTestCase):
    def test_admin_and_staff_roles_can_be_granted_either_dashboard(self):
        for role_code in ('ADMIN', 'STAFF'):
            with self.subTest(role_code=role_code):
                role = SimpleNamespace(is_default=True, code=role_code)
                available_codes = {
                    page['access_codename']
                    for page in get_permission_pages_for_role(role)
                }

                self.assertIn('access_admin_dashboard', available_codes)
                self.assertIn('access_staff_dashboard', available_codes)

    def test_admin_default_permissions_do_not_gain_reviewer_dashboard(self):
        self.assertIn('access_admin_dashboard', ADMIN_DEFAULT_PERMISSION_CODES)
        self.assertNotIn('access_staff_dashboard', ADMIN_DEFAULT_PERMISSION_CODES)

    def test_staff_default_permissions_do_not_gain_management_dashboard(self):
        self.assertIn('access_staff_dashboard', DEFAULT_ROLE_PERMISSIONS['STAFF'])
        self.assertNotIn('access_admin_dashboard', DEFAULT_ROLE_PERMISSIONS['STAFF'])
