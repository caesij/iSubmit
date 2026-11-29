from django.apps import AppConfig


class AuditsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'audits'
    verbose_name = 'Audit & Access Monitoring'

    def ready(self):
        from audits import signals  # noqa: F401
