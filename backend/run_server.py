"""Entry point for the packaged Windows executable and for `python run_server.py` on a school PC.

Initialises the SQLite database, applies migrations, collects static files, prints the LAN address and starts the server.
"""
import os
import socket
import sys
from pathlib import Path


def app_root() -> Path:
    return Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent


def lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def main() -> None:
    root = app_root()
    bundle = Path(getattr(sys, "_MEIPASS", root))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")
    os.environ.setdefault("RURALLEARN_ROOT", str(bundle))
    os.environ.setdefault("DATA_DIR", str(root / "data"))
    os.environ.setdefault("ALLOWED_HOSTS", "*")
    key_file = root / "data" / ".secret_key"
    (root / "data").mkdir(exist_ok=True)
    if not os.environ.get("SECRET_KEY"):  # generated on first run, never shipped inside the package
        if not key_file.exists():
            import secrets

            key_file.write_text(secrets.token_urlsafe(50))
        os.environ["SECRET_KEY"] = key_file.read_text().strip()
    port = os.environ.get("PORT", "8000")
    os.environ.setdefault("SITE_URL", f"http://{lan_ip()}:{port}")

    import django
    from django.core.management import call_command

    django.setup()
    if not list(Path(__file__).parent.glob("apps/users/migrations/0001_*.py")) and not getattr(sys, "frozen", False):
        call_command("makemigrations", interactive=False)
    call_command("migrate", interactive=False, verbosity=0)
    call_command("collectstatic", interactive=False, verbosity=0)
    print("=" * 60)
    print(" RuralLearn is running")
    print(f"   On this computer : http://127.0.0.1:{port}")
    print(f"   On the network   : http://{lan_ip()}:{port}   <- give this address to students")
    print(" Press Ctrl+C to stop.")
    print("=" * 60)
    from daphne.cli import CommandLineInterface

    CommandLineInterface().run(["-b", "0.0.0.0", "-p", port, "config.asgi:application"])


if __name__ == "__main__":
    main()
