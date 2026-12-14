from django.core.management.base import BaseCommand, CommandError

from apps.system.models import BackupRecord
from apps.system.services import restore_backup


class Command(BaseCommand):
    help = "Restore a backup by its record id (see the Backups page). Use --yes to confirm."

    def add_arguments(self, parser):
        parser.add_argument("backup_id", type=int)
        parser.add_argument("--yes", action="store_true")

    def handle(self, *args, **options):
        if not options["yes"]:
            raise CommandError("Restoring replaces current data. Re-run with --yes to confirm.")
        rec = BackupRecord.objects.filter(pk=options["backup_id"], status="COMPLETED").first()
        if not rec:
            raise CommandError("Backup not found.")
        self.stdout.write(restore_backup(rec))
