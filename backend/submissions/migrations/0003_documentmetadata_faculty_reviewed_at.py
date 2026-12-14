from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('submissions', '0002_course_classification_exclusive'),
    ]

    operations = [
        migrations.AddField(
            model_name='documentmetadata',
            name='faculty_reviewed_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
