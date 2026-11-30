from django.contrib import admin

from role_management.models import Role, RoleUserManagementRule


# Permission roles
@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('group', 'code', 'is_default', 'created_at')
    list_filter = ('code', 'is_default')
    search_fields = ('group__name', 'code')
    list_select_related = ('group',)
    readonly_fields = ('created_at',)


# Role user management rules
@admin.register(RoleUserManagementRule)
class RoleUserManagementRuleAdmin(admin.ModelAdmin):
    list_display = ('manager_role', 'target_role', 'can_add', 'can_edit', 'can_change_status', 'can_unlock')
    list_filter = ('manager_role', 'target_role', 'can_add', 'can_edit', 'can_change_status', 'can_unlock')
    search_fields = ('manager_role__group__name', 'target_role__group__name')
    list_select_related = ('manager_role', 'target_role')
