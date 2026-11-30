from django.contrib import admin

from accounts.models import (
    FacultyAccount,
    FacultyProfile,
    SecurityLoginRecord,
    StaffAccount,
    User,
)


# User accounts
@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = (
        'email',
        'employee_ID',
        'first_name',
        'last_name',
        'role',
        'is_active',
        'is_locked_out',
        'is_superuser',
    )
    list_filter = ('role', 'is_active', 'is_locked_out', 'is_superuser')
    search_fields = ('email', 'employee_ID', 'first_name', 'middle_name', 'last_name')
    ordering = ('last_name', 'first_name')
    list_select_related = ('role', 'role__group')
    readonly_fields = (
        'password',
        'role',
        'is_staff',
        'is_superuser',
        'locked_out_until',
        'date_joined',
        'updated_at',
        'last_login',
    )
    exclude = ('groups', 'user_permissions')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# Faculty profiles
@admin.register(FacultyProfile)
class FacultyProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'faculty_type')
    list_filter = ('faculty_type',)
    search_fields = ('user__email', 'user__first_name', 'user__last_name')
    list_select_related = ('user',)
    filter_horizontal = ('assigned_programs',)


# Faculty account proxy
@admin.register(FacultyAccount)
class FacultyAccountAdmin(UserAdmin):
    pass


# Staff account proxy
@admin.register(StaffAccount)
class StaffAccountAdmin(UserAdmin):
    pass


# Trusted device login records
@admin.register(SecurityLoginRecord)
class SecurityLoginRecordAdmin(admin.ModelAdmin):
    list_display = ('user', 'user_agent', 'first_seen', 'last_seen', 'expires_at')
    list_filter = ('first_seen', 'last_seen', 'expires_at')
    search_fields = ('user__email', 'user__first_name', 'user__last_name', 'user_agent')
    list_select_related = ('user',)
    readonly_fields = ('user', 'user_agent', 'first_seen', 'last_seen', 'expires_at')
    exclude = ('device_token_hash', 'session_key')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return True

    def has_delete_permission(self, request, obj=None):
        return False
