from django.conf import settings
from django.db import models


class AuditEvent(models.Model):
    class Action(models.TextChoices):
        AUTH_LOGIN = 'auth.login', 'Signed in'
        AUTH_LOGOUT = 'auth.logout', 'Signed out'
        USER_CREATE = 'user.create', 'User created'
        USER_UPDATE = 'user.update', 'User updated'
        USER_ACTIVATE = 'user.activate', 'User activated'
        USER_DEACTIVATE = 'user.deactivate', 'User deactivated'
        USER_UNLOCK = 'user.unlock', 'Account unlocked'
        ROLE_CREATE = 'role.create', 'Role created'
        ROLE_RENAME = 'role.rename', 'Role renamed'
        ROLE_DELETE = 'role.delete', 'Role deleted'
        ROLE_PERMISSION_UPDATE = 'role.permissions', 'Role permissions updated'
        ROLE_USER_ACCESS_UPDATE = 'role.user_access', 'Role user access updated'
        ROLE_NOTIFICATION_UPDATE = 'role.notifications', 'Role notifications updated'
        PROGRAM_CREATE = 'program.create', 'Program created'
        PROGRAM_UPDATE = 'program.update', 'Program updated'
        PROGRAM_DELETE = 'program.delete', 'Program deleted'
        SECTION_CREATE = 'program.section.create', 'Program section created'
        SECTION_UPDATE = 'program.section.update', 'Program section updated'
        SECTION_DELETE = 'program.section.delete', 'Program section deleted'
        COURSE_CREATE = 'program.course.create', 'Course created'
        COURSE_UPDATE = 'program.course.update', 'Course updated'
        COURSE_DELETE = 'program.course.delete', 'Course deleted'
        PROGRAM_COURSE_ATTACH = 'program.course.attach', 'Course added to program'
        PROGRAM_COURSE_REMOVE = 'program.course.remove', 'Course removed from program'
        PERIOD_CREATE = 'submission.period.create', 'Submission period created'
        PERIOD_UPDATE = 'submission.period.update', 'Submission period updated'
        PERIOD_STATUS = 'submission.period.status', 'Submission period status changed'
        REQUIREMENT_UPDATE = 'submission.requirement.update', 'Requirement updated'
        REQUIREMENT_STATUS = 'submission.requirement.status', 'Requirement status changed'
        SUBMISSION_REVIEW_START = 'submission.review.start', 'Submission review started'
        SUBMISSION_REVIEWED = 'submission.review.complete', 'Submission reviewed'
        SUBMISSION_RETURN = 'submission.return', 'Submission returned for revision'
        SUBMISSION_APPROVE = 'submission.approve', 'Submission approved'
        DOCUMENT_ARCHIVE = 'document.archive', 'Document archived'
        DOCUMENT_RESTORE = 'document.restore', 'Document restored'
        DOCUMENT_DELETE = 'document.delete', 'Document permanently deleted'
        ACCESS_ATTEMPT_RESET = 'access_attempt.reset', 'Access attempts cleared'

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='audit_events',
        null=True,
        blank=True,
    )
    actor_name = models.CharField(max_length=255, blank=True)
    action = models.CharField(max_length=50, choices=Action.choices)
    description = models.TextField()
    target_type = models.CharField(max_length=100, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    target_label = models.CharField(max_length=255, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=512, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ('-created_at', '-pk')
        indexes = [
            models.Index(fields=('action', '-created_at'), name='audits_action_time_idx'),
        ]
        verbose_name = 'Audit event'
        verbose_name_plural = 'Audit events'

    def __str__(self):
        return f'{self.get_action_display()} · {self.created_at:%Y-%m-%d %H:%M}'


class FailedLoginAttempt(models.Model):
    """Security history for failed authentication attempts, retained independently of Axes lockout counters."""

    username = models.CharField(max_length=255, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=512, blank=True)
    path_info = models.CharField(max_length=512, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ('-created_at', '-pk')
        indexes = [
            models.Index(fields=('username', '-created_at'), name='audits_fail_user_time_idx'),
        ]
        verbose_name = 'Failed login attempt'
        verbose_name_plural = 'Failed login attempts'

    def __str__(self):
        return f'{self.username or "Unknown account"} · {self.created_at:%Y-%m-%d %H:%M}'
