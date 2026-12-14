# PyInstaller (Windows)
Build on Windows (PyInstaller does not cross-compile): `scripts\build_executable.bat`. Output `dist/RuralLearnServer/RuralLearnServer.exe` plus `_internal`. On first run the exe creates `data/` next to itself (SQLite DB, media, backups, a generated secret key), runs migrations and starts the server, printing the LAN address.

**Before building:** run the project from source once so `makemigrations` has created the migration files (the packaged exe cannot generate them).
**Create the first admin:** from the source tree with the same `DATA_DIR`, or run `RuralLearnServer.exe` once then use `python manage.py createsuperuser` with `DATA_DIR` pointing at the exe's `data` folder.
**Test checklist:** exe starts; `http://127.0.0.1:8000` loads; login works; upload a PDF; play a video; restart keeps data. This build has NOT been tested; expect to add missing `hiddenimports` to `RuralLearn.spec` if PyInstaller reports `ModuleNotFoundError`.
