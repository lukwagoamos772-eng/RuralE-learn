"""Build the Windows server package:  python build_installer.py   (run on Windows, inside the backend venv)."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(ROOT / "backend" / "requirements" / "optional.txt")]) if "--with-optional" in sys.argv else None
subprocess.check_call([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(ROOT / "RuralLearn.spec")], cwd=ROOT)
print("\nBuilt: dist/RuralLearnServer/RuralLearnServer.exe")
print("Test it: run the exe, open http://127.0.0.1:8000, then log in with an account created via the first-run steps in docs/pyinstaller.md")
