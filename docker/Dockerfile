FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=config.settings.production RURALLEARN_ROOT=/app DATA_DIR=/data
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements /app/backend/requirements
RUN pip install --no-cache-dir -r backend/requirements/production.txt
COPY backend /app/backend
COPY frontend /app/frontend
COPY VERSION /app/VERSION
COPY docker/entrypoint.sh /entrypoint.sh
WORKDIR /app/backend
RUN useradd -m rural && mkdir -p /data && chmod +x /entrypoint.sh && chown -R rural /data /app
USER rural
EXPOSE 8000
CMD ["/entrypoint.sh"]
