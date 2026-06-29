# GPI ERP

GPI's ERP, built on **Odoo 19.0 (Community / LGPL-3)** and white-labelled as **GPI**.
All customisation lives in `gpi_*` addons - **no Odoo core files are modified**, so
upstream security patches stay easy to pull in.

---

## Start it up

Requires **Docker** + **Docker Compose**.

```bash
cp .env.example .env          # then edit the passwords
docker compose up -d --build  # builds the image, starts db + odoo + adminer
docker compose logs -f odoo   # watch the first-boot database init
```

That's it. On first boot the `gpi` database is created and initialised automatically
(`base`, `web`, `gpi_branding`, no demo data).

| Service | URL | Login |
|---------|-----|-------|
| **GPI (Odoo)** | http://localhost:8069 | `admin` / `admin` on a fresh DB |
| Adminer (DB UI) | http://localhost:8081 | server `db`, credentials from `.env` |

> **First login:** change the admin password, and rotate `ODOO_ADMIN_PASSWD`
> (the database master password) in `.env`.

Everyday commands:

```bash
docker compose stop            # stop
docker compose up -d           # start again (no rebuild)
docker compose down            # stop + remove containers (volumes/data kept)
docker compose build odoo      # rebuild after changing the Dockerfile/requirements
```

---

## Installing apps (Sales, CRM, Invoicing, …)

A fresh database has only the base + GPI branding - no business apps yet. Add them
in any **one** of these ways (you don't need all three):

### Way 1 - from the UI (no terminal, easiest)
1. Log in at http://localhost:8069 (`admin` / `admin`).
2. Top-left menu → **Apps**.
3. Type the app name (e.g. `CRM`), click **Activate**. Repeat for each app.
4. The app shows up in the top-left menu (refresh the page if you don't see it).

### Way 2 - one command (the helper script)
Installs a sensible starter set - Contacts, CRM, Sales, Invoicing, Inventory, Purchase:
```bash
cd ~/Documents/GitHub/gpi/odoo
./docker/install-apps.sh
```
Or choose your own (space-separated module names):
```bash
./docker/install-apps.sh crm account stock
```
> Tip: a module's name is its **Technical Name**, shown in the Apps screen when
> developer mode is on. Common ones: `crm`, `sale_management` (Sales),
> `account` (Invoicing), `stock` (Inventory), `purchase`, `hr` (Employees),
> `project`, `website`, `point_of_sale`.

### Way 3 - the raw commands (what the script runs)
```bash
cd ~/Documents/GitHub/gpi/odoo
docker compose stop odoo
docker compose run --rm --no-deps odoo odoo -i crm,account,stock --stop-after-init
docker compose up -d odoo
```

### ⚠️ Do NOT install apps with SQL
Editing the database to set a module's `state` to `installed` leaves it **broken**
(no tables, no data, no menus). SQL can only *queue* an install
(`state='to install'`), and Odoo still has to finish it on a `-u` run - so just use
Way 1 or Way 2 above.

### If something looks off
- **"no configuration file provided: not found"** → you're not in the project
  folder. Run `cd ~/Documents/GitHub/gpi/odoo` first.
- **Don't see the app after installing?** Refresh the browser (hard refresh:
  Cmd-Shift-R).
- **Invoicing asks for a country** the first time - that's normal; pick your
  company's country so it loads the right chart of accounts.
- **Never install** `l10n_hr_edi` or `project_hr_skills` (Enterprise-licensed).

---

## Local development (uv)

For working on addons with a fast edit/reload loop, run Odoo from source with
[**uv**](https://docs.astral.sh/uv/) and use Docker only for PostgreSQL.

```bash
# 1. Create the virtualenv + install deps (uv reads .python-version → 3.11)
uv venv
uv pip install -r requirements.txt

# 2. Start just the database
docker compose up -d db

# 3. Run Odoo from source against it
uv run ./odoo-bin \
  --addons-path=odoo/addons,addons \
  -d gpi --db_host=localhost --db_user=odoo --db_password=odoo \
  -i base,web,gpi_branding
```

Odoo is then on http://localhost:8069. PDF reports additionally need
`wkhtmltopdf` locally (`brew install wkhtmltopdf` on macOS) - not required for
general development.

> The Docker image installs the **same `requirements.txt` with uv**, so the
> container and your local venv stay in sync.

---

## Project layout

| Path | What it is |
|------|------------|
| `addons/gpi_branding/` | White-label addon (title, favicon, login, colours, links). Auto-installed. |
| `addons/gpi_branding_mail/` | Glue module: strips "Powered by Odoo" from emails (auto-installs with `mail`). |
| `addons/certificate/` | **GPI LGPL-3 replacement** for Odoo's Enterprise certificate module (signing for e-invoicing). |
| `addons/` (rest) | Stock Odoo 19 Community modules - **do not edit**. |
| `odoo/` | Odoo core - **do not edit**. |
| `Dockerfile`, `docker-compose.yml` | Dev image + stack (db, odoo, adminer). |
| `docker-compose.prod.yml`, `Caddyfile` | Production stack with Caddy TLS. |
| `docker/odoo.conf`, `docker/entrypoint.sh` | Server config + first-boot init. |

### Customising the brand

| What | Where |
|------|-------|
| Brand colour | `addons/gpi_branding/static/src/scss/branding_variables.scss` |
| Logo / favicon / icons | `addons/gpi_branding/static/src/img/` (regenerate: `python3 gen_assets.py`) |
| Product name in templates | `addons/gpi_branding/views/branding_templates.xml` |
| Login/company logo (after install) | Settings → Companies → GPI → Logo |
| Support URL | System Parameter `gpi_branding.support_url` |

Apply addon changes:

```bash
docker compose exec odoo python3 /opt/odoo/odoo-bin -c /etc/odoo/odoo.conf \
  -d gpi -u gpi_branding --stop-after-init
docker compose restart odoo
```

---

## Contributing to the GPI ERP

This repo is a long-lived fork of Odoo Community. The whole strategy is to keep
GPI's work cleanly separated from Odoo so we can keep pulling Odoo's fixes.

**The golden rule:** never edit `odoo/` or the stock `addons/`. Put every feature,
tweak, or override in a `gpi_*` addon. If you think you must change core, you almost
certainly want an addon that inherits/extends it instead.

### Adding a feature module

```text
addons/gpi_<feature>/
├── __manifest__.py     # name "GPI <Feature>", author "GPI", license "LGPL-3"
├── __init__.py
├── models/             # business logic (inherit Odoo models with _inherit)
├── views/              # XML views/menus
├── security/           # ir.model.access.csv + record rules
└── tests/              # TransactionCase tests
```

- Depend only on what you use; prefer `_inherit` over copying core code.
- License GPI addons **LGPL-3** (consistent with the base).
- Match the surrounding Odoo conventions (see `CONTRIBUTING.md` → Odoo guidelines).

### Dev loop

```bash
# install a new module
docker compose exec odoo python3 /opt/odoo/odoo-bin -c /etc/odoo/odoo.conf \
  -d gpi -i gpi_<feature> --stop-after-init && docker compose restart odoo

# run a module's tests (throwaway DB)
docker compose exec odoo python3 /opt/odoo/odoo-bin -c /etc/odoo/odoo.conf \
  -d gpi_test -i gpi_<feature> --test-enable --test-tags /gpi_<feature> --stop-after-init
```

### Licensing - what must be upheld

- The base is **LGPL-3**: commercial use and SaaS hosting are fine; keep the
  `LICENSE` and `COPYRIGHT` files; SaaS is not "distribution", so we owe no source.
- **Do not install or ship Odoo Enterprise (`OEEL-1`) modules.** Two still exist in
  the tree and must stay uninstalled: `l10n_hr_edi`, `project_hr_skills`.
  (Odoo's `certificate` was already replaced with our LGPL version.)
- Don't use the "Odoo" name/logo in GPI marketing or imply affiliation.

### Keeping up with Odoo security patches

```bash
git fetch upstream 19.0          # upstream = github.com/odoo/odoo (push disabled)
git merge upstream/19.0          # review, resolve, test, then push to your branch
```

Because we never touch core, these merges are usually clean.

### Branching

Branch from `19.0`; open PRs against `19.0`.

---

## Production

Use the production stack (multi-worker Odoo behind a Caddy TLS proxy):

```bash
# set DOMAIN and ODOO_WORKERS in .env first
docker compose -f docker-compose.prod.yml up -d --build
```

- Set `ODOO_WORKERS` to `(2 × CPU cores) + 1`.
- Set `DOMAIN` to your hostname; remove `tls internal` from `Caddyfile` for a public
  domain (Caddy then auto-provisions Let's Encrypt certs).
- After first boot, pin the public URL (see the snippet in `.env.example`).
- Back up the `gpi-db-data` (database) and `gpi-odoo-data` (filestore) volumes.
- Change every password in `.env`.

---

## License

Odoo Community and all GPI addons in this repository are licensed **LGPL-3**.
See `LICENSE` and `COPYRIGHT`.
