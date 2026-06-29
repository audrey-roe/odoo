#!/usr/bin/env bash
# Odoo / GPI container entrypoint.
#   * waits for PostgreSQL
#   * initialises the database with base + gpi_branding on first boot
#   * runs the server
set -euo pipefail

: "${DB_HOST:=db}"
: "${DB_PORT:=5432}"
: "${DB_USER:=odoo}"
: "${DB_PASSWORD:=odoo}"
: "${DB_NAME:=gpi}"
: "${ODOO_ADMIN_PASSWD:=admin}"
: "${ODOO_WORKERS:=0}"

export PGHOST="$DB_HOST" PGPORT="$DB_PORT" PGUSER="$DB_USER" PGPASSWORD="$DB_PASSWORD"

DB_ARGS=(
  --db_host="$DB_HOST"
  --db_port="$DB_PORT"
  --db_user="$DB_USER"
  --db_password="$DB_PASSWORD"
  --database="$DB_NAME"
  --db-filter="^${DB_NAME}$"
  --workers="$ODOO_WORKERS"
)

# The database master password is config-only (no CLI flag); inject it into the
# config from the environment on each boot.
CONF=/etc/odoo/odoo.conf
if grep -q '^admin_passwd' "$CONF"; then
  sed -i "s|^admin_passwd.*|admin_passwd = ${ODOO_ADMIN_PASSWD}|" "$CONF"
else
  printf '\nadmin_passwd = %s\n' "$ODOO_ADMIN_PASSWD" >> "$CONF"
fi

wait_for_db() {
  echo "⏳ Waiting for PostgreSQL at ${DB_HOST}:${DB_PORT} ..."
  local tries=0
  until pg_isready -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" >/dev/null 2>&1; do
    tries=$((tries + 1))
    if [ "$tries" -gt 60 ]; then
      echo "❌ PostgreSQL did not become ready in time." >&2
      exit 1
    fi
    sleep 1
  done
  echo "✅ PostgreSQL is ready."
}

db_initialised() {
  # True when the target DB exists AND has Odoo's module table.
  psql -d "$DB_NAME" -tAc "SELECT to_regclass('public.ir_module_module');" 2>/dev/null \
    | grep -q "ir_module_module"
}

# Only intercept the default `odoo` command; pass anything else straight through.
if [ "${1:-}" = "odoo" ] || [ "${1:-}" = "odoo-bin" ] || [ "$#" -eq 0 ]; then
  shift || true
  wait_for_db

  if ! db_initialised; then
    echo "🚀 First boot - initialising database '${DB_NAME}' with base + gpi_branding ..."
    python3 /opt/odoo/odoo-bin \
      -c /etc/odoo/odoo.conf \
      "${DB_ARGS[@]}" \
      -i base,web,gpi_branding \
      --without-demo=all \
      --stop-after-init
    echo "✅ Database initialised."
  fi

  echo "▶️  Starting Odoo (GPI) ..."
  exec python3 /opt/odoo/odoo-bin -c /etc/odoo/odoo.conf "${DB_ARGS[@]}" "$@"
fi

exec "$@"
