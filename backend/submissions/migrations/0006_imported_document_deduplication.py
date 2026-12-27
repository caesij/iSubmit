from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('submissions', '0005_rename_pds_cv_requirement')]

    operations = [
        migrations.AddField(model_name='importeddocumentrecord', name='content_sha256', field=models.CharField(default='', max_length=64), preserve_default=False),
        migrations.AddField(model_name='importeddocumentrecord', name='faculty_key', field=models.CharField(blank=True, max_length=128)),
        migrations.AddField(model_name='importeddocumentrecord', name='requirement_key', field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name='importeddocumentrecord', name='academic_year', field=models.CharField(blank=True, max_length=32)),
        migrations.AddField(model_name='importeddocumentrecord', name='semester', field=models.CharField(blank=True, max_length=32)),
        migrations.AddConstraint(model_name='importeddocumentrecord', constraint=models.UniqueConstraint(fields=('content_sha256', 'faculty_key', 'requirement_key', 'academic_year', 'semester'), name='uniq_imported_doc_context_checksum')),
    ]
