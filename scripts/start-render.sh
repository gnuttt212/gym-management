#!/bin/sh
set -eu

PORT="${PORT:-5000}"

# Render chạy chung web và Celery worker trong một Web Service.
celery -A app.workers.celery_app:celery_app worker \
  --loglevel=info \
  --concurrency=1 &

exec gunicorn run:app \
  --bind "0.0.0.0:$PORT" \
  --workers 1 \
  --threads 4 \
  --timeout 120
