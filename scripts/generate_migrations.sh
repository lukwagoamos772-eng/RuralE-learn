#!/usr/bin/env bash
# Generate and show the database migrations, then commit them to git.
set -e
cd "$(dirname "$0")/../backend"
python manage.py makemigrations
python manage.py makemigrations --check
git status --short apps/*/migrations
