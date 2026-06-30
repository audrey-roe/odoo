#!/usr/bin/env bash
# Install Odoo apps into the GPI database — the safe way (via Odoo's loader).
#
# Usage:
#   ./install-apps.sh                  # install the starter set
#   ./install-apps.sh crm account      # install specific apps (space-separated)
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f docker-compose.yml ]; then
  echo "❌ Run this from the project root (docker-compose.yml not found)." >&2
  exit 1
fi

DB="${DB_NAME:-gpi}"
STARTER="contacts,crm,sale_management,account,stock,purchase"
if [ "$#" -gt 0 ]; then
  MODULES=$(IFS=,; echo "$*")
else
  MODULES="$STARTER"
  echo "ℹ️  No apps given — installing the starter set."
fi

echo "📦 Installing into '${DB}': ${MODULES}"
docker compose up -d postgres
docker compose run --rm odoo odoo -d "${DB}" -i "${MODULES}" --stop-after-init
docker compose up -d
echo "✅ Done. Open http://localhost:8080 and refresh — the apps are in the top-left menu."
