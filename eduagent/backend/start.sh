#!/bin/sh
# Updates the database tables, then starts the server.
set -e
export APP_URL="${APP_URL:-http://localhost:8000}"
alembic upgrade head
exec uvicorn main:app --host 0.0.0.0 --port "${PORT:-8000}" --no-proxy-headers
