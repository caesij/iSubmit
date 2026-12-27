from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('submissions', '0003_documentmetadata_faculty_reviewed_at'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.AddField(
            model_name='requirement', name='template_file',
            field=models.FileField(blank=True, upload_to='requirement-templates/'),
        ),
        migrations.CreateModel(
            name='DocumentArchiveBatch',
            fields=[('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                    ('source_filename', models.CharField(max_length=255)), ('imported_at', models.DateTimeField(auto_now_add=True)),
                    ('manifest_version', models.PositiveSmallIntegerField(default=1)), ('record_count', models.PositiveIntegerField(default=0)),
                    ('checksum_verified', models.BooleanField(default=False)), ('package_sha256', models.CharField(max_length=64, unique=True)),
                    ('uploaded_by', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL))],
            options={'ordering': ['-imported_at']},
        ),
        migrations.CreateModel(
            name='ImportedDocumentRecord',
            fields=[('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                    ('original_file', models.FileField(upload_to='imported-document-archives/')),
                    ('original_filename', models.CharField(max_length=512)), ('snapshot', models.JSONField(default=dict)),
                    ('source_record_id', models.CharField(blank=True, max_length=64)), ('created_at', models.DateTimeField(auto_now_add=True)),
                    ('batch', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='documents', to='submissions.documentarchivebatch'))],
            options={'ordering': ['-created_at']},
        ),
    ]
