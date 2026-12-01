#!/bin/bash
# Membuat akun login dari peran. Kata sandi dibaca dari variabel lingkungan (.env), bukan ditulis di kode.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
  CREATE ROLE etl_user    LOGIN PASSWORD '${ETL_PASSWORD}'     IN ROLE role_engineer;
  CREATE ROLE analis_demo LOGIN PASSWORD '${ANALYST_PASSWORD}' IN ROLE role_analyst;
  CREATE ROLE viewer_demo LOGIN PASSWORD '${VIEWER_PASSWORD}'  IN ROLE role_viewer;
EOSQL
