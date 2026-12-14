import os
import shutil
import sqlite3
import subprocess
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.utils import timezone

DEFAULTS = {
    "institution_name": "RuralLearn Academy",
    "institution_logo": "",
    "contact_email": "support@example.org",
    "contact_phone": "",
    "contact_address": "",
    "academic_year": "2026",
    "grading_scale": [{"letter": "A", "min": 80}, {"letter": "B", "min": 70}, {"letter": "C", "min": 60}, {"letter": "D", "min": 50}, {"letter": "F", "min": 0}],
    "certificates_enabled": True,
    "certificate_authority": "Head of Institution",
    "max_upload_mb_document": 50,
    "max_upload_mb_video": 500,
    "allow_registration": True,
    "notifications_email_enabled": False,
    "ai_enabled": True,
    "ai_model": "",
    "transcription_enabled": True,
    "whisper_model": "base",
    "points": {"lesson_complete": 10, "quiz_pass": 20, "course_complete": 100, "assignment_submit": 15, "attendance_streak": 5},
}
PUBLIC_KEYS = ["institution_name", "institution_logo", "contact_email", "contact_phone", "contact_address", "academic_year", "allow_registration"]


def get_setting(key: str):
    from .models import SystemSetting

    row = SystemSetting.objects.filter(key=key).first()
    return row.value if row is not None else DEFAULTS[key]


def all_settings() -> dict:
    from .models import SystemSetting

    data = dict(DEFAULTS)
    data.update({row.key: row.value for row in SystemSetting.objects.filter(key__in=DEFAULTS.keys())})
    return data


def letter_grade(percentage: float) -> str:
    scale = sorted(get_setting("grading_scale"), key=lambda r: r["min"], reverse=True)
    for row in scale:
        if percentage >= row["min"]:
            return row["letter"]
    return scale[-1]["letter"] if scale else "-"


def _db_path() -> Path | None:
    db = settings.DATABASES["default"]
    return Path(db["NAME"]) if db["ENGINE"].endswith("sqlite3") and db["NAME"] != ":memory:" else None


def create_backup(user=None, note: str = ""):
    from .models import BackupRecord

    stamp = timezone.now().strftime("%Y%m%d-%H%M%S")
    db = settings.DATABASES["default"]
    settings.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    try:
        if db["ENGINE"].endswith("sqlite3"):
            src = _db_path()
            if src is None:
                raise RuntimeError("In-memory database cannot be backed up.")
            target = settings.BACKUP_DIR / f"rurallearn-{stamp}.sqlite3"
            source, dest = sqlite3.connect(src), sqlite3.connect(target)
            with dest:
                source.backup(dest)
            source.close()
            dest.close()
            engine = "sqlite"
        else:
            target = settings.BACKUP_DIR / f"rurallearn-{stamp}.dump"
            env = dict(os.environ, PGPASSWORD=db.get("PASSWORD", ""))
            subprocess.run(["pg_dump", "-Fc", "-h", db["HOST"], "-p", str(db["PORT"]), "-U", db["USER"], "-f", str(target), db["NAME"]],
                           check=True, env=env, capture_output=True, timeout=3600)
            engine = "postgresql"
        return BackupRecord.objects.create(filename=target.name, size_bytes=target.stat().st_size, engine=engine, note=note, created_by=user)
    except FileNotFoundError:
        return BackupRecord.objects.create(filename=f"failed-{stamp}", status="FAILED", note="pg_dump is not installed on this server.", created_by=user)
    except Exception as exc:  # noqa: BLE001
        return BackupRecord.objects.create(filename=f"failed-{stamp}", status="FAILED", note=str(exc)[:250], created_by=user)


def restore_backup(record, user=None) -> str:
    """Restore a backup file. A safety backup is taken first. Restart the server afterwards."""
    path = settings.BACKUP_DIR / os.path.basename(record.filename)
    if not path.is_file():
        raise FileNotFoundError("Backup file is missing from disk.")
    create_backup(user, note="Automatic safety backup before restore")
    db = settings.DATABASES["default"]
    if db["ENGINE"].endswith("sqlite3"):
        check = sqlite3.connect(path)
        try:
            if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Backup failed the integrity check.")
        finally:
            check.close()
        connection.close()
        shutil.copyfile(path, _db_path())
    else:
        env = dict(os.environ, PGPASSWORD=db.get("PASSWORD", ""))
        subprocess.run(["pg_restore", "--clean", "--if-exists", "-h", db["HOST"], "-p", str(db["PORT"]), "-U", db["USER"], "-d", db["NAME"], str(path)],
                       check=True, env=env, capture_output=True, timeout=3600)
    return "Restore finished. Restart the server to make sure all connections use the restored data."
