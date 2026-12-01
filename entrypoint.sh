#!/bin/sh
set -e

if [ "$#" -gt 0 ]; then
    exec "$@"
fi

echo "Collecting static files..."
python manage.py collectstatic --noinput

echo "Starting ASGI server..."
exec uvicorn config.asgi:application \
    --host 0.0.0.0 \
    --port "${PORT:-8000}"
