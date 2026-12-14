# RuralLearn: Rural E-Learning Management System

Offline-first, low-bandwidth LMS for schools with unreliable Internet. Django + Django REST Framework backend, vanilla HTML/CSS/JS frontend (no frameworks, no CDNs, no paid APIs), installable PWA.

> **Status (v1.1.0):** the code was written and reviewed in an environment without Django or Internet access. It has been syntax-checked, statically checked for undefined names and broken JavaScript imports, and its pure-JavaScript unit tests pass, but the Django test suite, migrations and the packaged `.exe` have **not been executed yet**. Run "First run" and "Testing" below on your machine (or push to GitHub, where `.github/workflows/ci.yml` runs them) and report any failure. See "Known limitations".

## Features
Role-based portals (Admin, Teacher, Student, Parent) · courses → modules → lessons with video/PDF/text · HTTP-range video streaming with resume · assignments with secure uploads and grading · quizzes (MCQ, true/false, short answer) with automatic grading and a question bank · progress and course-completion rules · attendance and timetable · digital library · announcements, private messages, discussion forum with moderation · certificates (PDF + public verification) · points, badges, leaderboard · analytics dashboards and CSV/HTML/PDF reports · audit log · backups/restore · system settings (grading scale, limits) · optional local AI Study Companion (Ollama) · optional local transcription (faster-whisper) · LAN WebRTC classroom · global search · assignment-due reminders, quiz-available alerts and optional email/browser notifications · learning-time and weak-lesson analytics · attendance bonus points · dark/light/system themes, responsive 320px→4K, foldable safe-areas.

## Architecture
```
User -> responsive browser (HTML/CSS/JS, PWA) -> REST API (/api/v1) -> Django REST Framework
     -> apps (users, courses, assessments, community, ...) -> SQLite (local) / PostgreSQL (prod)
     -> media storage (local filesystem; optional MinIO) ; optional Redis ; optional Ollama ; optional Whisper
     -> Channels/WebSockets (classroom signalling)
```
Backend apps live in `backend/apps/`: `users` (auth, roles, parent links), `academics` (subjects, classes, timetable), `courses` (content, enrollment, progress), `assessments` (assignments, quizzes), `community` (announcements, messages, notifications, forum), `library`, `attendance`, `certificates`, `gamification`, `audit`, `system` (settings, backups, health), `ai_assistant` (AI + transcripts), `classroom` (WebRTC), `reports` (dashboards, exports), `core` (permissions, validators, file serving, pages).

The frontend is a role-aware single-page shell (`frontend/app.html` + ES modules). The server only serves `/student/...` pages to students, `/admin/...` to admins, etc., and every API endpoint enforces permissions again. See `docs/architecture.md` for the deliberate differences from the original per-page file list.

## Requirements
Python 3.12+. PostgreSQL 16 only for production. Optional: Ollama, `faster-whisper`, Redis, Docker.

## First run (Windows, local/LAN)
```
scripts\install_local.bat      (creates venv, installs, makemigrations, migrate, createsuperuser, optional demo data)
scripts\start_local.bat        (prints the LAN address; students open http://SERVER-IP:8000)
```
Linux/macOS: `scripts/start_local_server.sh`. Manual:
```
cd backend
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements/development.txt
python manage.py makemigrations       # first time only; commit the generated migrations afterwards
python manage.py migrate
python manage.py createsuperuser      # creates an ADMIN
python manage.py seed_demo_data       # optional, fictional data, DEBUG only
python manage.py runserver 0.0.0.0:8000
```
Demo accounts (development only): `admin_demo`, `teacher_demo`, `parent_demo`, `student1`..`student4`; password from `DEMO_PASSWORD` (default `Demo@12345`). Never use it in production.

## Environment variables
See `.env.example` (SECRET_KEY, DEBUG, DATABASE_URL or DB_*, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, EMAIL_*, REDIS_URL, OLLAMA_URL, MEDIA_ROOT, STATIC_ROOT, TIME_ZONE...). `.env` is git-ignored.

## Testing
```
cd backend
python manage.py check
python manage.py makemigrations --check
python manage.py test tests --settings=config.settings.testing
```
JavaScript: `for f in $(find frontend -name '*.js'); do node --check $f; done` and `node --test frontend/tests/core.test.mjs`.

Scheduled job (assignment-due reminders): `python manage.py send_reminders` daily (cron, or `scripts\send_reminders.bat` in Windows Task Scheduler).

## API documentation
Swagger UI at `/api/docs/`, OpenAPI schema at `/api/schema/` (assets bundled locally, works offline).

## Packaging (Windows .exe)
`scripts\build_executable.bat` or `python build_installer.py` -> `dist/RuralLearnServer/RuralLearnServer.exe`. Details and the test checklist: `docs/pyinstaller.md`.

## Production (Linux)
`docker compose up -d --build` (nginx + gunicorn/uvicorn + PostgreSQL + Redis) or a systemd service (`deployment/`). See `docs/deployment.md`.

## Backup and restore
Admin -> Backups, or `python manage.py backup_db` / `python manage.py restore_db ID --yes`. SQLite uses a safe online copy; PostgreSQL uses `pg_dump -Fc` / `pg_restore`.

## Security summary
Hashed passwords, JWT + session, login lockout and throttling, role + object-level permissions, parent links, upload allow-list with magic-number checks and generated names, private media served via permission-checked views, CSP and security headers, CSRF-safe cookie settings, audit log, no secrets in repo. Details: `docs/security.md`.

## Troubleshooting
`docs/troubleshooting.md`.

## Known limitations
Django suite and packaging not executed yet (see status). Migration files are not shipped: they are generated on first run (`makemigrations`) and should then be committed (`scripts/generate_migrations.sh`); the Docker entrypoint generates them if absent. Not implemented: fill-in-the-blank/matching question types, librarian/support roles, learning-time tracking for non-video lessons, offline download of whole lessons. Transcription needs `pip install faster-whisper`. WebRTC is a peer-to-peer mesh intended for small LAN groups and needs HTTPS or localhost for camera access. Real-time chat/notifications use polling (30 s / 15 s); WebSockets are used by the classroom only. Celery is not used: transcription runs on an in-process thread. Frontend tests are limited to syntax/import checks.
