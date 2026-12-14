# Deployment

## 1. Vercel + Supabase Only (Full Stack in One Vercel Project)
RuralLearn uses **Vercel Services** (currently in Beta on all Vercel plans) defined in `vercel.json` to deploy both the static `frontend/` and the Django `backend/` (`config/wsgi.py`, Python Fluid Compute) together in one Vercel project, backed by **Supabase** PostgreSQL (and optional Supabase Storage).

### A. Supabase Setup
1. Create a Supabase project and copy the **Transaction pooler** URI (port `6543`, IPv4-compatible) from **Project Settings → Database → Connect**:
   ```text
   postgresql://postgres.<PROJECT_REF>:<DB_PASSWORD>@aws-0-<REGION>.pooler.supabase.com:6543/postgres?sslmode=require
   ```
2. *(Optional, recommended for persistent file uploads on Vercel)* Create a private bucket in **Supabase Storage** (e.g., `rurallearn-media`) and generate S3 keys under **Project Settings → Storage → S3 Access Keys**.
3. Run database migrations and create your first admin user once from your local machine against Supabase:
   ```sh
   cd backend
   pip install -r requirements/production.txt
   DATABASE_URL="postgresql://postgres.<PROJECT_REF>:<DB_PASSWORD>@aws-0-<REGION>.pooler.supabase.com:6543/postgres?sslmode=require" python manage.py migrate
   DATABASE_URL="postgresql://postgres.<PROJECT_REF>:<DB_PASSWORD>@aws-0-<REGION>.pooler.supabase.com:6543/postgres?sslmode=require" python manage.py createsuperuser
   ```

### B. Vercel Setup
1. Import `knowledgebased22-design/RuralE-learn` in Vercel (Root Directory: `.`).
2. Add these **Environment Variables** in Vercel Project Settings:
   - `DJANGO_SETTINGS_MODULE` = `config.settings.production`
   - `SECRET_KEY` = `<50+ random characters>`
   - `DATABASE_URL` = `<your Supabase Transaction Pooler URI>`
   - `DB_SSLMODE` = `require`
   - `HTTPS_ENABLED` = `True`
   - `ALLOWED_HOSTS` = `.vercel.app` (or your custom domain)
   - `SITE_URL` = `https://<your-project>.vercel.app`
   - *(Optional Supabase Storage)* `USE_MINIO=true`, `MINIO_BUCKET=rurallearn-media`, `MINIO_ENDPOINT=https://<PROJECT_REF>.supabase.co/storage/v1/s3`, `MINIO_REGION=<region>`, `MINIO_ACCESS_KEY=...`, `MINIO_SECRET_KEY=...`
3. Deploy! Both the frontend (`/`, `/login/`, `/student/*`, etc.) and backend (`/api/v1/*`, `/files/*`, `/django-admin/`) are served from the same Vercel domain with zero Render dependency.

> **Vercel Serverless Notes**:
> - Vercel Functions cap individual HTTP request/response bodies at **4.5 MB**.
> - Local filesystem (`/var/task`) is read-only; `DATA_DIR` automatically falls back to `/tmp/rurallearn_data` on Vercel, so enable Supabase Storage (`USE_MINIO=true`) for persistent uploaded media.

## 2. Docker (Self-Hosted / VPS)
`cp .env.example .env`, set `SECRET_KEY`, `DB_PASSWORD` (or `DATABASE_URL`), `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`; then `docker compose up -d --build`. First admin: `docker compose exec web python manage.py createsuperuser`.

## 3. Linux VPS without Docker
Install Python 3.12, PostgreSQL 16, nginx. Create DB and user, venv, `pip install -r backend/requirements/production.txt`, `.env`, `python manage.py migrate && python manage.py collectstatic`, install `deployment/rurallearn.service`, use `deployment/nginx.conf`. HTTPS: certbot on nginx, then `HTTPS_ENABLED=true`.
