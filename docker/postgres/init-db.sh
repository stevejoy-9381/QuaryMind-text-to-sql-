#!/bin/bash
set -e

echo "=========================================================="
echo "Initializing QueryMind PostgreSQL Databases & Roles"
echo "=========================================================="

# 1. Create databases if not already present
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    SELECT 'CREATE DATABASE retail_demo' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'retail_demo')\gexec
    SELECT 'CREATE DATABASE querymind_app' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'querymind_app')\gexec
EOSQL

echo "Databases 'retail_demo' and 'querymind_app' verified."

# 2. Apply Retail Demo schema (tables, foreign keys, constraints)
echo "Applying retail_demo schema from schema.sql..."
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "retail_demo" -f /docker-entrypoint-initdb.d/scripts/schema.sql

# 3. Apply Retail Demo roles and read-only guardrails (qm_readonly with 5s timeout)
echo "Applying retail_demo security roles from roles.sql..."
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "retail_demo" -f /docker-entrypoint-initdb.d/scripts/roles.sql

# 4. Optional data generator / seed data execution
if [ "$SEED_DATA" = "true" ] || [ "$SEED_DATA" = "1" ]; then
    echo "SEED_DATA is enabled."
    if [ -f /docker-entrypoint-initdb.d/scripts/seed.sql ]; then
        echo "Executing /docker-entrypoint-initdb.d/scripts/seed.sql..."
        psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "retail_demo" -f /docker-entrypoint-initdb.d/scripts/seed.sql
    elif command -v python3 >/dev/null 2>&1 && [ -f /docker-entrypoint-initdb.d/scripts/generate_data.py ]; then
        echo "Executing python data generator..."
        python3 /docker-entrypoint-initdb.d/scripts/generate_data.py || true
    else
        echo "Data generator ready: Run 'make seed' to populate 5000+ demo retail rows with planted facts."
    fi
fi

echo "=========================================================="
echo "QueryMind Database Initialization Complete!"
echo "=========================================================="
