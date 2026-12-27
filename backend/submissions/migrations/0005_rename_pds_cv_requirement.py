from django.db import migrations


def rename_pds_cv(apps, schema_editor):
    RequirementTemplate = apps.get_model('submissions', 'RequirementTemplate')
    Requirement = apps.get_model('submissions', 'Requirement')
    db = schema_editor.connection.alias
    if not RequirementTemplate.objects.using(db).filter(requirement_title__iexact='CV').exists():
        RequirementTemplate.objects.using(db).filter(requirement_title__iexact='PDS/CV').update(requirement_title='CV')
    for requirement in Requirement.objects.using(db).filter(requirement_title__iexact='PDS/CV').iterator():
        if not Requirement.objects.using(db).filter(period_id=requirement.period_id, requirement_title__iexact='CV').exclude(pk=requirement.pk).exists():
            requirement.requirement_title = 'CV'
            requirement.save(update_fields=['requirement_title'])


def reverse_rename(apps, schema_editor):
    RequirementTemplate = apps.get_model('submissions', 'RequirementTemplate')
    Requirement = apps.get_model('submissions', 'Requirement')
    db = schema_editor.connection.alias
    if not RequirementTemplate.objects.using(db).filter(requirement_title__iexact='PDS/CV').exists():
        RequirementTemplate.objects.using(db).filter(requirement_title__iexact='CV').update(requirement_title='PDS/CV')
    for requirement in Requirement.objects.using(db).filter(requirement_title__iexact='CV').iterator():
        if not Requirement.objects.using(db).filter(period_id=requirement.period_id, requirement_title__iexact='PDS/CV').exclude(pk=requirement.pk).exists():
            requirement.requirement_title = 'PDS/CV'
            requirement.save(update_fields=['requirement_title'])


class Migration(migrations.Migration):
    dependencies = [('submissions', '0004_backup_templates')]
    operations = [migrations.RunPython(rename_pds_cv, reverse_rename)]
