# Deployment

## 1. Supabase (PostgreSQL + Optional Storage)
1. Create a Supabase project and copy the **Connection Pooler** URI (port `6543`, Transaction mode) or Direct PostgreSQL URI (port `5432`) with `?sslmode=require`.
2. Configure your backend `.env` / host environment:
   - `DJANGO_SETTINGS_MODULE=config.settings.production`
   - `SECRET_KEY=<50+ random characters>`
   - `DATABASE_URL=postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres?sslmode=require`
   - `ALLOWED_HOSTS=<your-backend-domain>,<your-vercel-domain>`
   - `CSRF_TRUSTED_ORIGINS=https://<your-frontend>.vercel.app,https://<your-backend-domain>`
   - `CORS_ALLOWED_ORIGINS=https://<your-frontend>.vercel.app`
3. Optional media storage on Supabase Storage (S3-compatible):
   - Set `USE_MINIO=true`, `MINIO_BUCKET=<bucket>`, `MINIO_ENDPOINT=https://<ref>.supabase.co/storage/v1/s3`, `MINIO_REGION=<region>`, `MINIO_ACCESS_KEY=...`, `MINIO_SECRET_KEY=...`.
4. Run migrations and create the initial admin against Supabase:
   ```sh
   cd backend
   python manage.py migrate
   python manage.py createsuperuser
   ```

## 2. Vercel (Frontend)
- `vercel.json` + `scripts/vercel-build.mjs` package `frontend/` as a Vercel Build Output v3 static app (preserving `/ui/*` paths, clean routes `/login/`, `/register/`, `/student/*`, etc.).
- Import the GitHub repository in Vercel (Root Directory: `.`), then set the **Environment Variable**:
  - `BACKEND_URL=https://<your-django-backend-domain>`
- When `BACKEND_URL` is set, Vercel automatically proxies `/api/*`, `/files/*`, and `/django-admin/*` same-origin to your Django + Supabase backend.

## 3. Docker (Self-Hosted / VPS)
`cp .env.example .env`, set `SECRET_KEY`, `DB_PASSWORD` (or `DATABASE_URL`), `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`; then `docker compose up -d --build`. First admin: `docker compose exec web python manage.py createsuperuser`.

## 4. Linux VPS without Docker
Install Python 3.12, PostgreSQL 16, nginx. Create DB and user, venv, `pip install -r backend/requirements/production.txt`, `.env`, `python manage.py migrate && python manage.py collectstatic`, install `deployment/rurallearn.service`, use `deployment/nginx.conf`. HTTPS: certbot on nginx, then `HTTPS_ENABLED=true`.

## Notes
Media is served through Django so permissions are checked; nginx buffers are tuned for range requests. Back up `/data` (media) and the database. Logs rotate under `data/logs`.
