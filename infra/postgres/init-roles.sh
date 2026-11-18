#!/bin/sh
# Runs once, when the database volume is first created.
# rise20_owner owns the schema and runs migrations; rise20_app is what the API connects as.
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" \
  -v owner_password="$RISE20_OWNER_PASSWORD" \
  -v app_password="$RISE20_APP_PASSWORD" <<'SQL'
CREATE ROLE rise20_owner LOGIN PASSWORD :'owner_password';
CREATE ROLE rise20_app LOGIN PASSWORD :'app_password';
CREATE DATABASE rise20 OWNER rise20_owner;
SQL
