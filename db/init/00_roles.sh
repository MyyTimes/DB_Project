#!/bin/bash
# Runs first (as POSTGRES_USER = fabersql_owner) when the database volume is created.
# Creates the restricted application role that Flask connects with.
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    ALTER DATABASE "$POSTGRES_DB" SET timezone TO 'UTC';

    CREATE ROLE fabersql_app LOGIN PASSWORD '${FABERSQL_APP_PASSWORD}';
    GRANT CONNECT ON DATABASE "$POSTGRES_DB" TO fabersql_app;
    GRANT USAGE ON SCHEMA public TO fabersql_app;
EOSQL
