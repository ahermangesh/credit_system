#!/bin/bash

set -e

echo "Waiting for PostgreSQL..."
while ! python -c "import psycopg2; psycopg2.connect(
    dbname='$POSTGRES_DB',
    user='$POSTGRES_USER',
    password='$POSTGRES_PASSWORD',
    host='$POSTGRES_HOST',
    port='$POSTGRES_PORT'
)" 2>/dev/null; do
    echo "PostgreSQL not ready yet. Retrying in 2s..."
    sleep 2
done
echo "PostgreSQL is ready."

echo "Applying migrations..."
python manage.py migrate --noinput

echo "Ingesting initial data..."
python manage.py ingest_data

echo "Starting server..."
gunicorn credit_system.wsgi:application --bind 0.0.0.0:8000 --workers 3
