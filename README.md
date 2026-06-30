# GPI — Odoo (White-Labelled)

GPI's ERP, built on **Odoo 19.0 Community** running from the **official Odoo
image** with our custom addons layered on top via `/mnt/extra-addons`. No fork,
no building from source — Odoo is pulled as an image and we only own our addons.

Branding (the **GPI** white-label) lives entirely in [`addons/gpi_branding`](addons/gpi_branding).

## Environments

| Environment | Compose file | URL | SSL |
|-------------|--------------|-----|-----|
| Local | `docker-compose.yml` | http://localhost:8080 | No |
| Staging | `docker-compose.staging.yml` | https://odoo-test.gpi.ng | Let's Encrypt |

## Quick start (local)

```bash
# 1. Start the stack (pulls odoo:19.0, postgres:16, nginx on first run)
docker compose up -d

# 2. Create the database (first time only) — installs base + GPI branding
docker compose exec odoo odoo -d gpi -i base,gpi_branding --without-demo=all --stop-after-init
docker compose restart odoo
```

Then open **http://localhost:8080**.

- **Master password** (DB manager): `admin`
- **Database**: `gpi`
- Log in: `admin` / `admin` (change it immediately).

Direct access (bypassing nginx): http://localhost:8069 · DB manager:
http://localhost:8069/web/database/manager

### Create / reset a login
```bash
docker compose exec odoo odoo shell -d gpi < create_admin.py     # create admin@gpi.com / admin123
docker compose exec odoo odoo shell -d gpi < reset_password.py   # reset 'admin' to admin123
```

## Installing apps

Add business apps any **one** of these ways:

**A — UI:** top-left menu → **Apps** → search → **Activate**.

**B — helper script** (starter set: Contacts, CRM, Sales, Invoicing, Inventory, Purchase):
```bash
./install-apps.sh                 # starter set
./install-apps.sh crm account     # or specific modules (space-separated)
```

**C — manual:**
```bash
docker compose run --rm odoo odoo -d gpi -i crm,account,stock --stop-after-init
docker compose restart odoo
```

> ⚠️ Never install apps by editing the database (`state='installed'`) directly —
> it leaves the module broken. Always go through Odoo's loader (A/B/C above).

## Custom addons (white-label & beyond)

All custom modules live in `addons/` and are mounted into the image at
`/mnt/extra-addons` (searched **before** the image's core addons, so we can
override them).

```
addons/
└── gpi_branding/          # GPI white-label (title, favicon, login, colours, PWA, links)
    ├── __manifest__.py
    ├── controllers/       # PWA webmanifest rebrand
    ├── models/            # support-link override
    ├── static/            # logo, favicon, brand SCSS, JS
    ├── views/             # template overrides
    └── data/              # company logo/name, system params
```

After adding or editing a module:
```bash
docker compose restart odoo
# or, to reload its XML/Python into the DB:
docker compose run --rm odoo odoo -d gpi -u <module> --stop-after-init && docker compose restart odoo
```
Then in Odoo: **Apps → Update Apps List → Install**.

### Adjust the GPI brand
| What | Where |
|------|-------|
| Logo / favicon / icons | `addons/gpi_branding/static/src/img/` (regenerate: `python3 gen_assets.py`) |
| Brand colour | `addons/gpi_branding/static/src/scss/branding_variables.scss` |
| Login/company logo | Settings → Companies → GPI → upload logo |
| Support link | System Parameter `gpi_branding.support_url` |

## Contributing — building GPI's ERP

This repo is a thin overlay; **you only ever touch `addons/`** (and the deploy
config). Odoo core is the upstream image — don't vendor or patch it.

1. **Branch off `staging`:** `git checkout -b feature/<thing>`.
2. **Add a module** under `addons/<your_module>/` with an `__manifest__.py`
   (license `LGPL-3`, `depends` on the apps you extend). Use `gpi_branding` as a
   template for structure.
3. **Run it locally:** `docker compose restart odoo`, then install via
   `./install-apps.sh <your_module>` (or the Apps UI).
4. **Keep it upgrade-safe:** extend via inheritance (`_inherit`, view xpath,
   JS `patch`) instead of editing core — that's how `gpi_branding` stays clean
   across Odoo upgrades.
5. **Licensing:** ship your modules as `LGPL-3`. Do **not** install Odoo's
   Enterprise (`OEEL-1`) modules without a subscription.
6. **PR into `staging`.** Staging deploys to https://odoo-test.gpi.ng.

## Useful commands

```bash
docker compose up -d                 # start
docker compose logs -f odoo          # follow Odoo logs
docker compose restart odoo          # restart Odoo (after addon changes)
docker compose down                  # stop (keeps data)
docker compose down -v               # stop + WIPE database/filestore

docker compose exec odoo odoo shell -d gpi          # Odoo shell
docker compose exec postgres psql -U odoo -d gpi    # psql
```

## Staging

```bash
cp .env.staging.example .env         # fill in real passwords
docker compose -f docker-compose.staging.yml up -d
```
Staging differences: nginx on 80/443 with Let's Encrypt, multi-worker, addons &
config from named volumes (provisioned by ops), Postgres not exposed.

## Troubleshooting

- **Port 8080 in use** → change `"8080:80"` to e.g. `"8888:80"` in `docker-compose.yml`.
- **Don't see an app after install** → hard-refresh the browser (Cmd-Shift-R).
- **Start fresh** → `docker compose down -v && docker compose up -d` then re-run
  the database-create step.
- **"no configuration file provided"** → run `docker compose …` from this folder.
