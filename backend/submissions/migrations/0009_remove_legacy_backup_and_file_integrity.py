from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('submissions', '0008_documentsubmission_file_integrity'),
    ]

    operations = [
        # Remove imported ZIP-backup records. Requirement.template_file, created
        # by the same historical migration as the archive models, is preserved.
        migrations.DeleteModel(name='ImportedDocumentRecord'),
        migrations.DeleteModel(name='DocumentArchiveBatch'),
        # Remove the separate submission SHA/integrity tracking introduced later.
        migrations.RemoveField(
            model_name='documentsubmission',
            name='file_integrity_checked_at',
        ),
        migrations.RemoveField(
            model_name='documentsubmission',
            name='file_integrity_status',
        ),
        migrations.RemoveField(
            model_name='documentsubmission',
            name='file_sha256',
        ),
    ]
