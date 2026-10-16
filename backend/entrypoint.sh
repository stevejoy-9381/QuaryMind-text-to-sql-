#!/bin/sh
set -e

# Run database migrations if DATABASE_URL_APP is configured
if [ -n "$DATABASE_URL_APP" ]; then
  echo "Applying application database migrations (Alembic)..."
  alembic upgrade head || echo "Alembic migrations skipped or failed, continuing..."
fi

exec "$@"
