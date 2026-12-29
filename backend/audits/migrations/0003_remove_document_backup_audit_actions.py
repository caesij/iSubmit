from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('audits', '0002_alter_auditevent_action'),
    ]

    operations = [
        migrations.AlterField(
            model_name='auditevent',
            name='action',
            field=models.CharField(
                max_length=50,
                choices=[
                    ('auth.login', 'Signed in'),
                    ('auth.logout', 'Signed out'),
                    ('user.create', 'User created'),
                    ('user.update', 'User updated'),
                    ('user.activate', 'User activated'),
                    ('user.deactivate', 'User deactivated'),
                    ('user.unlock', 'Account unlocked'),
                    ('role.create', 'Role created'),
                    ('role.rename', 'Role renamed'),
                    ('role.delete', 'Role deleted'),
                    ('role.permissions', 'Role permissions updated'),
                    ('role.user_access', 'Role user access updated'),
                    ('role.notifications', 'Role notifications updated'),
                    ('program.create', 'Program created'),
                    ('program.update', 'Program updated'),
                    ('program.delete', 'Program deleted'),
                    ('program.section.create', 'Program section created'),
                    ('program.section.update', 'Program section updated'),
                    ('program.section.delete', 'Program section deleted'),
                    ('program.course.create', 'Course created'),
                    ('program.course.update', 'Course updated'),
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
                    ('submission.approve', 'Submission approved'),
                    ('document.archive', 'Document archived'),
                    ('document.restore', 'Document restored'),
                    ('document.delete', 'Document permanently deleted'),
                    ('access_attempt.reset', 'Access attempts cleared'),
                    ('audit.purge', 'Oldest audit records deleted'),
                    ('audit.export', 'Audit trail exported'),
                ],
            ),
        ),
    ]
