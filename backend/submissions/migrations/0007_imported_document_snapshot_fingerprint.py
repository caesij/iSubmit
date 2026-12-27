import hashlib
import json

from django.db import migrations, models


def populate_snapshot_fingerprints(apps, schema_editor):
    ImportedDocumentRecord = apps.get_model(
        'submissions',
        'ImportedDocumentRecord',
    )

    database = schema_editor.connection.alias

    for record in ImportedDocumentRecord.objects.using(database).iterator(
        chunk_size=500
    ):
        snapshot = (
            record.snapshot
            if isinstance(record.snapshot, dict)
            else {}
        )

        normalized = dict(snapshot)
        
        ignored_fields = (
            'path',
            'record_id',
            'exported_at',
            'faculty_id',
            'requirement_id',
        )

        for field in ignored_fields:
            normalized.pop(field, None)

        payload = json.dumps(
            normalized,
            sort_keys=True,
            separators=(',', ':'),
            ensure_ascii=False,
            default=str,
        )

        record.snapshot_sha256 = hashlib.sha256(
            payload.encode('utf-8')
        ).hexdigest()

        record.save(update_fields=['snapshot_sha256'])


class Migration(migrations.Migration):

    dependencies = [
        ('submissions', '0006_imported_document_deduplication'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='importeddocumentrecord',
            name='uniq_imported_doc_context_checksum',
        ),

        migrations.AddField(
            model_name='importeddocumentrecord',
            name='snapshot_sha256',
            field=models.CharField(
                max_length=64,
                blank=True,
                default='',
                editable=False,
            ),
            preserve_default=False,
        ),

        migrations.RunPython(
            populate_snapshot_fingerprints,
            migrations.RunPython.noop,
        ),

        migrations.AlterField(
            model_name='importeddocumentrecord',
            name='snapshot_sha256',
            field=models.CharField(
                max_length=64,
                unique=True,
                editable=False,
            ),
        ),
    ]
