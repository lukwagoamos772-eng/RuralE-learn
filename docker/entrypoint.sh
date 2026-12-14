#!/bin/sh
# Container start-up: create migrations only if the repository does not ship them, then migrate and serve.
set -e
cd /app/backend
if [ -z "$(ls apps/users/migrations/0001_*.py 2>/dev/null)" ]; then
  echo "No committed migrations found - generating them (commit them to your repository for reproducible deployments)."
  python manage.py makemigrations --noinput
fi
python manage.py migrate --noinput
python manage.py collectstatic --noinput
exec gunicorn config.asgi:application -c gunicorn.conf.py
