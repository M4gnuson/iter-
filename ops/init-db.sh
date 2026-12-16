#!/bin/sh
set -e
export ITER_PASSWORD="$(cat /run/secrets/db_password)"
psql -v ON_ERROR_STOP=1 --username postgres --dbname iter <<'SQL'
\getenv pass ITER_PASSWORD
CREATE ROLE iter LOGIN PASSWORD :'pass' NOSUPERUSER NOCREATEDB NOCREATEROLE;
GRANT USAGE, CREATE ON SCHEMA public TO iter;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
unset ITER_PASSWORD
