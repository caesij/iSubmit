from django.contrib import admin

from audits.models import AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'action', 'actor_name', 'target_label', 'ip_address')
    list_filter = ('action', 'created_at')
    search_fields = ('actor_name', 'description', 'target_label', 'ip_address')
    ordering = ('-created_at',)
    date_hierarchy = 'created_at'
    readonly_fields = tuple(field.name for field in AuditEvent._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
