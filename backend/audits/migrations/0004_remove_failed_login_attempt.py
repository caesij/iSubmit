from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('audits', '0003_auditevent_audit_purge_action'),
    ]

    operations = [
        migrations.DeleteModel(name='FailedLoginAttempt'),
    ]
