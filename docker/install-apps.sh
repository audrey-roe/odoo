#!/usr/bin/env bash
# Install (or update) Odoo apps in the GPI database - the safe way.
#
# Usage:
#   ./docker/install-apps.sh                 # install the starter set
#   ./docker/install-apps.sh crm account     # install specific apps (space-separated)
#
# It stops Odoo, installs via Odoo's own loader, and starts Odoo again.
set -euo pipefail

# Always run from the project root, no matter where it's called from.
cd "$(dirname "$0")/.."

if [ ! -f docker-compose.yml ]; then
  echo "❌ docker-compose.yml not found - run this from inside the project." >&2
  exit 1
fi

STARTER="contacts,crm,sale_management,account,stock,purchase"
if [ "$#" -gt 0 ]; then
  MODULES=$(IFS=,; echo "$*")   # join args with commas
else
  MODULES="$STARTER"
  echo "ℹ️  No apps given - installing the starter set."
fi

PORT=$(grep -E '^ODOO_PORT=' .env 2>/dev/null | cut -d= -f2 | tr -d '[:space:]')
PORT=${PORT:-8069}

echo "📦 Installing into the 'gpi' database: ${MODULES}"
docker compose up -d db
docker compose stop odoo
docker compose run --rm --no-deps odoo odoo -i "${MODULES}" --stop-after-init
docker compose up -d odoo

echo "⏳ Waiting for Odoo to come back up ..."
for _ in $(seq 1 60); do
  if curl -fsS -m 5 "http://localhost:${PORT}/web/health" >/dev/null 2>&1; then
    echo "✅ Done. Open http://localhost:${PORT} and refresh - the apps are in the top-left menu."
    exit 0
  fi
  sleep 2
done
echo "⚠️  Odoo didn't report healthy within ~2 min. Check the logs: docker compose logs -f odoo" >&2
exit 1
