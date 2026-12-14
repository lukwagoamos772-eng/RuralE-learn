from django.core.management.base import BaseCommand, CommandError

from apps.system.services import create_backup


class Command(BaseCommand):
    help = "Create a database backup in BACKUP_DIR."

    def handle(self, *args, **options):
        rec = create_backup(note="CLI backup")
        if rec.status != "COMPLETED":
            raise CommandError(rec.note)
        self.stdout.write(self.style.SUCCESS(f"Backup created: {rec.filename} ({rec.size_bytes} bytes)"))
