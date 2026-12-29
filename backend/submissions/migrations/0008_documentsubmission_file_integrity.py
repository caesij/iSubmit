from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('submissions', '0007_imported_document_snapshot_fingerprint'),
    ]

    operations = [
        migrations.AddField(
            model_name='documentsubmission',
            name='file_sha256',
            field=models.CharField(blank=True, default='', max_length=64),
        ),
        migrations.AddField(
            model_name='documentsubmission',
            name='file_integrity_status',
            field=models.CharField(
                choices=[
                    ('UNVERIFIED', 'Unverified'),
                    ('VERIFIED', 'Verified'),
                    ('MISSING', 'Missing'),
                    ('CORRUPTED', 'Corrupted'),
                    ('UNAVAILABLE', 'Storage unavailable'),
                ],
                db_index=True,
                default='UNVERIFIED',
                max_length=12,
            ),
        ),
        migrations.AddField(
            model_name='documentsubmission',
            name='file_integrity_checked_at',
            field=models.DateTimeField(blank=True, db_index=True, null=True),
        ),
    ]
