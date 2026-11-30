from django.contrib import admin

from notifications.models import (
    DeadlineReminder,
    Notification,
    NotificationPreference,
    RoleNotificationSetting,
)


# Notification preferences
@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ('user', 'notification_type', 'enabled', 'email_enabled', 'system_enabled')
    list_filter = ('notification_type', 'enabled', 'email_enabled', 'system_enabled')
    search_fields = ('user__email', 'user__first_name', 'user__last_name')
    list_select_related = ('user',)


# Role notification settings
@admin.register(RoleNotificationSetting)
class RoleNotificationSettingAdmin(admin.ModelAdmin):
    list_display = ('role', 'notification_type', 'enabled')
    list_filter = ('notification_type', 'enabled')
    search_fields = ('role__group__name', 'role__code', 'notification_type')
    list_select_related = ('role', 'role__group')


# User notifications
@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'notification_type', 'title', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read', 'created_at')
    search_fields = ('user__email', 'user__first_name', 'user__last_name', 'title', 'message')
    list_select_related = ('user',)
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)
    date_hierarchy = 'created_at'


# Deadline reminder records
@admin.register(DeadlineReminder)
class DeadlineReminderAdmin(admin.ModelAdmin):
    list_display = ('period', 'faculty', 'deadline_snapshot', 'sent_by', 'sent_at')
    list_filter = ('deadline_snapshot', 'sent_at')
    search_fields = (
        'period__academic_year',
        'faculty__email',
        'faculty__first_name',
        'faculty__last_name',
    )
    list_select_related = ('period', 'faculty', 'sent_by')
    readonly_fields = ('period', 'faculty', 'deadline_snapshot', 'sent_by', 'sent_at')
    ordering = ('-sent_at',)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return True

    def has_delete_permission(self, request, obj=None):
        return False
