# Database
SQLite (default, file `data/db.sqlite3`) for local mode; PostgreSQL via `DATABASE_URL` or `DB_*` variables for production. No credentials in code.

Key constraints: unique email/username, `uniq_enrollment(student,course)`, `uniq_submission(assignment,student)`, `uniq_quiz_attempt(quiz,student,attempt_number)`, `uniq_certificate(student,course)`, `uniq_parent_student`, `uniq_point_ref(user,ref_key)` (idempotent rewards), check constraints on percentages, marks and timetable times. Queries use `select_related`/`prefetch_related` and pagination (20 per page, max 200). Multi-step operations (enrol, submit, grade, attempt start/submit, attendance) are wrapped in transactions.

Migrations: generate with `python manage.py makemigrations`, commit them, apply with `migrate`.
