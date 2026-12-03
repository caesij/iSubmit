from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from notifications.models import (
    NOTIFICATION_TYPE_AUDIENCES,
    NOTIFICATION_TYPE_DESCRIPTIONS,
    Notification,
    NotificationPreference,
    RoleNotificationSetting,
)
from notifications.services import (
    ensure_default_role_notification_settings,
    ensure_default_user_security_notification_preferences,
    notify_role_subscribers,
    notify_user,
)
from role_management.models import Role
from role_management.services import ensure_default_roles

User = get_user_model()
NotificationType = NotificationPreference.NotificationType


class NotificationDeliveryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_default_roles()
        ensure_default_role_notification_settings()

        cls.admin_role = Role.objects.get(code=Role.Code.ADMIN, is_default=True)
        cls.staff_role = Role.objects.get(code=Role.Code.STAFF, is_default=True)
        cls.faculty_role = Role.objects.get(code=Role.Code.FACULTY, is_default=True)

    def create_user(self, email, role, employee_id):
        return User.objects.create_user(
            email=email,
            password='Test-password-123!',
            role=role,
            first_name='Test',
            middle_name='',
            last_name='User',
            employee_ID=employee_id,
        )

    @patch('notifications.services.send_mass_mail')
    @patch('notifications.services.send_to_user')
    def test_submission_status_notification_goes_only_to_uploader(
        self,
        mock_send_to_user,
        mock_send_mass_mail,
    ):
        uploader = self.create_user(
            'uploader@example.com', self.faculty_role, 'TEST-001'
        )
        other_faculty = self.create_user(
            'other@example.com', self.faculty_role, 'TEST-002'
        )

        with self.captureOnCommitCallbacks(execute=True):
            delivered = notify_user(
                uploader,
                NotificationType.SUBMISSION_APPROVED,
                'Submission Approved',
                'Your document was approved.',
                send_email_notification=False,
            )

        self.assertEqual(delivered, 1)
        self.assertTrue(
            Notification.objects.filter(
                user=uploader,
                notification_type=NotificationType.SUBMISSION_APPROVED,
            ).exists()
        )
        self.assertFalse(
            Notification.objects.filter(
                user=other_faculty,
                notification_type=NotificationType.SUBMISSION_APPROVED,
            ).exists()
        )
        mock_send_to_user.assert_called_once()
        mock_send_mass_mail.assert_not_called()

    @patch('notifications.services.send_mass_mail')
    @patch('notifications.services.send_to_user')
    def test_upload_alert_targets_only_roles_subscribed_to_event(
        self,
        mock_send_to_user,
        mock_send_mass_mail,
    ):
        admin = self.create_user(
            'admin@example.com', self.admin_role, 'TEST-003'
        )
        staff = self.create_user(
            'staff@example.com', self.staff_role, 'TEST-004'
        )
        faculty = self.create_user(
            'faculty@example.com', self.faculty_role, 'TEST-005'
        )

        with self.captureOnCommitCallbacks(execute=True):
            delivered = notify_role_subscribers(
                NotificationType.NEW_DOCUMENT_SUBMITTED,
                'New Document Submission',
                'A faculty member submitted a document.',
                send_email_notification=False,
            )

        self.assertEqual(delivered, 2)
        self.assertEqual(
            set(Notification.objects.values_list('user_id', flat=True)),
            {admin.pk, staff.pk},
        )
        self.assertFalse(
            Notification.objects.filter(user=faculty).exists()
        )
        self.assertEqual(mock_send_to_user.call_count, 2)
        mock_send_mass_mail.assert_not_called()

    @patch('notifications.services.send_mass_mail')
    @patch('notifications.services.send_to_user')
    def test_disabled_personal_preference_blocks_delivery(
        self,
        mock_send_to_user,
        mock_send_mass_mail,
    ):
        admin = self.create_user(
            'disabled-admin@example.com', self.admin_role, 'TEST-006'
        )
        NotificationPreference.objects.create(
            user=admin,
            notification_type=NotificationType.NEW_DOCUMENT_SUBMITTED,
            enabled=False,
        )

        with self.captureOnCommitCallbacks(execute=True):
            delivered = notify_role_subscribers(
                NotificationType.NEW_DOCUMENT_SUBMITTED,
                'New Document Submission',
                'A faculty member submitted a document.',
            )

        self.assertEqual(delivered, 0)
        self.assertFalse(Notification.objects.filter(user=admin).exists())
        mock_send_to_user.assert_not_called()
        mock_send_mass_mail.assert_not_called()

    @patch('notifications.services.send_mass_mail')
    @patch('notifications.services.send_to_user')
    def test_custom_role_can_subscribe_without_an_application_permission(
        self,
        mock_send_to_user,
        mock_send_mass_mail,
    ):
        group = Group.objects.create(name='Document Monitoring')
        custom_role = Role.objects.create(group=group, is_default=False)
        monitor = self.create_user(
            'monitor@example.com', custom_role, 'TEST-007'
        )
        RoleNotificationSetting.objects.create(
            role=custom_role,
            notification_type=NotificationType.DOCUMENT_RESUBMITTED,
            enabled=True,
        )

        with self.captureOnCommitCallbacks(execute=True):
            delivered = notify_role_subscribers(
                NotificationType.DOCUMENT_RESUBMITTED,
                'Document Resubmitted',
                'A faculty member resubmitted a document.',
                send_email_notification=False,
            )

        self.assertEqual(delivered, 1)
        self.assertTrue(Notification.objects.filter(user=monitor).exists())
        mock_send_to_user.assert_called_once()
        mock_send_mass_mail.assert_not_called()

    def test_new_login_security_preference_is_created_for_every_new_user(self):
        users = (
            self.create_user('security-admin@example.com', self.admin_role, 'SEC-001'),
            self.create_user('security-staff@example.com', self.staff_role, 'SEC-002'),
            self.create_user('security-faculty@example.com', self.faculty_role, 'SEC-003'),
        )

        for user in users:
            preference = NotificationPreference.objects.get(
                user=user,
                notification_type=NotificationType.NEW_LOGIN,
            )
            self.assertTrue(preference.enabled)
            self.assertTrue(preference.email_enabled)
            self.assertTrue(preference.system_enabled)

    def test_security_preference_initialization_repairs_existing_users(self):
        user = self.create_user(
            'existing-security-user@example.com',
            self.faculty_role,
            'SEC-004',
        )
        NotificationPreference.objects.filter(
            user=user,
            notification_type=NotificationType.NEW_LOGIN,
        ).delete()

        created = ensure_default_user_security_notification_preferences()

        self.assertEqual(len(created), 1)
        preference = NotificationPreference.objects.get(
            user=user,
            notification_type=NotificationType.NEW_LOGIN,
        )
        self.assertTrue(preference.enabled)
        self.assertTrue(preference.email_enabled)
        self.assertTrue(preference.system_enabled)

    def test_every_notification_event_has_an_audience(self):
        event_values = {value for value, _ in NotificationType.choices}
        self.assertEqual(event_values, set(NOTIFICATION_TYPE_AUDIENCES))
        self.assertEqual(event_values, set(NOTIFICATION_TYPE_DESCRIPTIONS))

    def test_default_settings_initialization_does_not_overwrite_manual_changes(self):
        setting = RoleNotificationSetting.objects.get(
            role=self.admin_role,
            notification_type=NotificationType.NEW_DOCUMENT_SUBMITTED,
        )
        setting.enabled = False
        setting.save(update_fields=['enabled'])

        ensure_default_role_notification_settings()

        setting.refresh_from_db()
        self.assertFalse(setting.enabled)

    @patch('notifications.services.send_mass_mail')
    @patch('notifications.services.send_to_user')
    def test_role_level_setting_blocks_direct_user_notification(
        self,
        mock_send_to_user,
        mock_send_mass_mail,
    ):
        faculty = self.create_user(
            'no-status-alert@example.com', self.faculty_role, 'TEST-008'
        )
        RoleNotificationSetting.objects.filter(
            role=self.faculty_role,
            notification_type=NotificationType.SUBMISSION_APPROVED,
        ).update(enabled=False)

        with self.captureOnCommitCallbacks(execute=True):
            delivered = notify_user(
                faculty,
                NotificationType.SUBMISSION_APPROVED,
                'Submission Approved',
                'Your document was approved.',
            )

        self.assertEqual(delivered, 0)
        self.assertFalse(Notification.objects.filter(user=faculty).exists())
        mock_send_to_user.assert_not_called()
        mock_send_mass_mail.assert_not_called()


class NotificationReadViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_default_roles()
        cls.faculty_role = Role.objects.get(
            code=Role.Code.FACULTY,
            is_default=True,
        )

    def setUp(self):
        self.user = User.objects.create_user(
            email='notification-reader@example.com',
            password='Test-password-123!',
            role=self.faculty_role,
            first_name='Notification',
            middle_name='',
            last_name='Reader',
            employee_ID='NOTIF-READ-001',
        )
        self.client.force_login(self.user)

    def create_notification(self):
        return Notification.objects.create(
            user=self.user,
            notification_type=NotificationType.SYSTEM_ANNOUNCEMENT,
            title='Test announcement',
            message='This is a test notification.',
            link='/notifications/',
        )

    def test_ajax_view_marks_notification_read_and_returns_unread_count(self):
        notification = self.create_notification()

        response = self.client.post(
            reverse('notifications:mark_read', args=[notification.pk]),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'success': True,
            'notification_id': notification.pk,
            'is_read': True,
            'unread_count': 0,
        })
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)

    def test_manual_mark_as_read_returns_to_notification_list(self):
        notification = self.create_notification()

        response = self.client.post(
            reverse('notifications:mark_read', args=[notification.pk]),
            {'return_to_list': '1'},
        )

        self.assertRedirects(response, reverse('notifications:notification_list'))
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)

