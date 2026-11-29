from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='AuditEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('actor_name', models.CharField(blank=True, max_length=255)),
                ('action', models.CharField(choices=[
                    ('auth.login', 'Signed in'), ('auth.logout', 'Signed out'),
                    ('user.create', 'User created'), ('user.update', 'User updated'),
                    ('user.activate', 'User activated'), ('user.deactivate', 'User deactivated'),
                    ('user.unlock', 'Account unlocked'), ('role.create', 'Role created'),
                    ('role.rename', 'Role renamed'), ('role.delete', 'Role deleted'),
                    ('role.permissions', 'Role permissions updated'),
                    ('role.user_access', 'Role user access updated'),
                    ('role.notifications', 'Role notifications updated'),
                    ('program.create', 'Program created'), ('program.update', 'Program updated'),
                    ('program.delete', 'Program deleted'), ('program.section.create', 'Program section created'),
                    ('program.section.update', 'Program section updated'), ('program.section.delete', 'Program section deleted'),
                    ('program.course.create', 'Course created'), ('program.course.update', 'Course updated'),
                    ('program.course.delete', 'Course deleted'),
                    ('program.course.attach', 'Course added to program'),
                    ('program.course.remove', 'Course removed from program'),
                    ('submission.period.create', 'Submission period created'),
                    ('submission.period.update', 'Submission period updated'),
                    ('submission.period.status', 'Submission period status changed'),
                    ('submission.requirement.update', 'Requirement updated'),
                    ('submission.requirement.status', 'Requirement status changed'),
                    ('submission.review.start', 'Submission review started'),
                    ('submission.review.complete', 'Submission reviewed'),
                    ('submission.return', 'Submission returned for revision'),
                    ('submission.approve', 'Submission approved'), ('document.archive', 'Document archived'),
                    ('document.restore', 'Document restored'), ('document.delete', 'Document permanently deleted'),
                    ('access_attempt.reset', 'Access attempts cleared'),
                ], max_length=50)),
                ('description', models.TextField()),
                ('target_type', models.CharField(blank=True, max_length=100)),
                ('target_id', models.CharField(blank=True, max_length=64)),
                ('target_label', models.CharField(blank=True, max_length=255)),
                ('ip_address', models.GenericIPAddressField(blank=True, null=True)),
                ('user_agent', models.CharField(blank=True, max_length=512)),
                ('metadata', models.JSONField(blank=True, default=dict)),
                ('created_at', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('actor', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='audit_events', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Audit event',
                'verbose_name_plural': 'Audit events',
                'ordering': ('-created_at', '-pk'),
            },
        ),
        migrations.AddIndex(
            model_name='auditevent',
            index=models.Index(fields=['action', '-created_at'], name='audits_action_time_idx'),
        ),
    ]
