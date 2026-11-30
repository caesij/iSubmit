from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='preferred_dashboard',
            field=models.CharField(
                choices=[
                    ('MANAGEMENT', 'Management Dashboard'),
                    ('REVIEWER', 'Reviewer Dashboard'),
                ],
                default='MANAGEMENT',
                max_length=12,
            ),
        ),
    ]
