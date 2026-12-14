#!/usr/bin/env bash
# Linux/macOS equivalent of start_local.bat
set -e
cd "$(dirname "$0")/../backend"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements/development.txt
python manage.py makemigrations --noinput
python manage.py migrate --noinput
echo "Server address for students: http://$(hostname -I | awk '{print $1}'):8000"
python manage.py runserver 0.0.0.0:8000
