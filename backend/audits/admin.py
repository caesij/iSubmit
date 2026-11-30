from django.contrib import admin

from audits.models import AuditEvent, FailedLoginAttempt
from audits.privacy import mask_ip_address


# Audit events
@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'action', 'actor_name', 'safe_target_label', 'masked_ip_address')
    list_filter = ('action', 'created_at')
    search_fields = ('actor_name', 'description', 'target_label', 'ip_address')
    ordering = ('-created_at',)
    exclude = ('ip_address', 'metadata', 'target_label', 'description')
    readonly_fields = tuple(
        field.name for field in AuditEvent._meta.fields
        if field.name not in {'ip_address', 'metadata', 'target_label', 'description'}
    ) + ('masked_ip_address', 'safe_metadata', 'safe_target_label', 'safe_description')

    @admin.display(description='IP address')
    def masked_ip_address(self, obj):
        return mask_ip_address(obj.ip_address) or '—'

    @admin.display(description='Target')
    def safe_target_label(self, obj):
        label = obj.target_label or '—'
        if obj.action == AuditEvent.Action.ACCESS_ATTEMPT_RESET and ' · ' in label:
            return (obj.metadata or {}).get('attempt_username') or label.split(' · ', 1)[0]
        return label

    @admin.display(description='Description')
    def safe_description(self, obj):
        if (
            obj.action == AuditEvent.Action.ACCESS_ATTEMPT_RESET
            and not (obj.metadata or {}).get('attempt_username')
        ):
            return 'Cleared failed sign-in attempts for an unknown account.'
        return obj.description

    @admin.display(description='Metadata')
    def safe_metadata(self, obj):
        metadata = dict(obj.metadata or {})
        metadata.pop('attempt_ip_address', None)
        return metadata

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# Failed login attempts
@admin.register(FailedLoginAttempt)
class FailedLoginAttemptAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'username', 'ip_address', 'path_info', 'user_agent')
    list_filter = ('created_at',)
    search_fields = ('username', 'ip_address', 'path_info', 'user_agent')
    ordering = ('-created_at', '-pk')
    readonly_fields = ('username', 'ip_address', 'user_agent', 'path_info', 'created_at')
    date_hierarchy = 'created_at'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return True

    def has_delete_permission(self, request, obj=None):
        return False
