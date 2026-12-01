from django.core.management import BaseCommand, call_command
from django.core.management.base import CommandError
from django.db import connection

from submissions.models import SubmissionPeriod
from submissions.slots import sync_upload_slots


class Command(BaseCommand):
    help = "Applies database migrations and synchronizes upload slots."

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            raise CommandError("PostgreSQL is required.")

        verbosity = options["verbosity"]

        # 1. Apply database migrations
        self.stdout.write("Applying database migrations...")

        call_command(
            "migrate",
            interactive=False,
            verbosity=verbosity,
        )

        # 2. Synchronize existing active submission periods
        self.stdout.write("Synchronizing upload slots...")

        periods = SubmissionPeriod.objects.filter(status=SubmissionPeriod.ReqStatus.ACTIVE)

        for period in periods:
            sync_upload_slots(period)

        self.stdout.write(self.style.SUCCESS("Database initialization completed."))
