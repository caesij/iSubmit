from django.db import migrations, models
from django.db.models import Q


def normalize_existing_course_classifications(apps, schema_editor):
    """Keep OJT as the winner for legacy rows that have both flags enabled."""
    Course = apps.get_model('submissions', 'Course')
    Course.objects.filter(is_ojt=True, has_lab=True).update(has_lab=False)


class Migration(migrations.Migration):
    dependencies = [
        ('submissions', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(
            normalize_existing_course_classifications,
            reverse_code=migrations.RunPython.noop,
        ),
        migrations.AddConstraint(
            model_name='course',
            constraint=models.CheckConstraint(
                condition=Q(is_ojt=False) | Q(has_lab=False),
                name='course_ojt_or_lab_exclusive',
            ),
        ),
    ]
