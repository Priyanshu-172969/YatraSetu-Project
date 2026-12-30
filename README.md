# YatraSetu: Bharat Temple Heritage Platform

> **Tagline:** Explore India. Plan Better. Travel Further.  
> **Stack:** Python 3.13, Flask 3.1 (Blueprints), MySQL 8.4/8.0 (InnoDB + connection pooling), Authlib (Google OIDC / GitHub OAuth), Jinja2, unified vanilla CSS3, vanilla JavaScript (zero frameworks, ORMs, or CDNs)

---

## 1. Overview

YatraSetu is a curated **Temple Heritage Explorer and Private Trip Planner** cataloging **300 active temples** across **32 States & Union Territories** of India with:

- **Independent `serial_no` (1–300)** public ordering alongside permanent **`destination_id`** primary keys (URLs, foreign keys, saved places, trips, and budgets never renumber).
- **283 / 300** verified Wikimedia Commons photographs with `400px` / `800px` WebP responsive variants (`srcset`), resized web originals (max `1600px`, progressive JPEG q82), and full licensing metadata in [docs/IMAGE_CREDITS.md](docs/IMAGE_CREDITS.md). The remaining **17** temples render honest fallback cards (zero unrelated substitutes).
- **9 preserved indicative 3-hub budgets** (IDs `15, 16, 20` — New Delhi, Kolkata, Bengaluru) with 8 itemized `DECIMAL(10,2)` cost components and server-computed totals. Zero fares are fabricated for the remaining **297** temples.
- **Multi-user accounts & strict ownership isolation:** Email/password (Werkzeug scrypt, equalized signup hashing, async email dispatch, non-enumerating responses, optional `EMAIL_BACKEND=console` dev backend refused in production), Google OIDC (PKCE S256), and GitHub OAuth. Step-up re-authentication guards OAuth link/unlink, email changes revoke other sessions and notify the old address, and `user_id` ownership is enforced on every itinerary, stop, and saved-place route.
- **Separate protected Admin Workspace** (`/admin/login` → `/manage/destinations`, `/manage/budgets`, `/manage/legacy-trips`): environment-configured credentials (`ADMIN_USERNAME` + `ADMIN_PASSWORD_HASH`), non-destructive **archive / restore** workflow (instead of hard deletes), full **budget estimate CRUD** with server-computed `Decimal` totals, and legacy unassigned trip governance.
- **Performance & accessibility:** MySQL connection pool, versioned static URLs with immutable `Cache-Control`, stdlib gzip compression, single unified stylesheet (`static/css/style.css`), accessible ARIA searchable combobox, windowed ellipsis pagination, print stylesheet for trips & budgets, mobile collapsible filters, and clamped `progressbar` ARIA values.
- **Non-destructive archives:** `data/future_phases/` (21 reserved future-phase temples) and `data/excluded_destinations.csv` (55 excluded non-temple records; see [docs/TEMPLE_EXCLUSIONS.md](docs/TEMPLE_EXCLUSIONS.md)).

---

## 2. Architecture & 10-Table Schema

```text
app.py                      # App factory, ProxyFix, CSRF, CSP, gzip, static versioning, /healthz, /favicon.ico
wsgi.py                     # Production WSGI entrypoint (gunicorn / waitress)
config.py                   # Env config & fail-fast production validator
db.py                       # Lazy MySQLConnectionPool, parameterized helpers, escape_like()
import_data.py              # Safe CSV importer (default skip-conflicts; --strict, --reconcile, --update-existing-details)
init_db.py / migrate_db.py  # Additive schema bootstrap & idempotent V2->V3 migration
services/                   # auth_helpers, catalog_service, db_proxy, email_service, oauth_service, rate_limit, security
blueprints/                 # public, auth, account, trips (unified /trips), admin (destinations, budgets, legacy trips)
sql/                        # schema.sql, migrations/, sample_queries.sql (DB-agnostic, rollback-safe), data_dictionary.md
static/css/style.css        # Single unified stylesheet (merged cascade)
static/js/                  # main.js & v3.js (strict CSP, zero inline scripts/styles)
Dockerfile / docker-compose.yml  # Slim non-root Python 3.13 + gunicorn + MySQL 8.4
```

**Tables (InnoDB, `utf8mb4`):** `destination_core`, `destination_details`, `budget_estimates`, `users`, `oauth_accounts`, `auth_tokens`, `saved_destinations`, `trip_plans`, `trip_plan_destinations`, `rate_limits`. See [sql/data_dictionary.md](sql/data_dictionary.md), [docs/er_diagram_and_normalization.md](docs/er_diagram_and_normalization.md), and [docs/viva_prep.md](docs/viva_prep.md).

---

## 3. Local Setup & Running

### 3.1 Install Dependencies & Configure `.env`
```powershell
pip install -r requirements.txt
Copy-Item .env.example .env
```
Key variables in `.env` (never commit `.env`):
- `SECRET_KEY` — generate with `python -c "import secrets; print(secrets.token_hex(32))"`.
- `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD` (use a dedicated non-root user in production).
- `ADMIN_USERNAME` and `ADMIN_PASSWORD_HASH` (generate with `python generate_admin_hash.py`; fail-closed if unset).
- `EMAIL_BACKEND=console` (opt-in local dev only; prints verification/reset links to stdout; refused in `APP_ENV=production`), or configure real `SMTP_*` variables.
- Optional OAuth: `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` and `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` (unconfigured providers are cleanly hidden on login/register pages).
- Privacy page details: `PRIVACY_HOSTING_INFO`, `PRIVACY_DB_PROVIDER`, `PRIVACY_SMTP_PROVIDER`, `PRIVACY_LOG_RETENTION`, `PRIVACY_BACKUP_RETENTION`, `PRIVACY_CONTACT_EMAIL` (**required** in `APP_ENV=production`).
- `TRUSTED_PROXY_COUNT` (`0` for direct local dev; set `>0` behind Nginx/Caddy/load balancer to enable `ProxyFix`).

### 3.2 Initialize & Import Data
```powershell
python init_db.py
python import_data.py --validate-only
python import_data.py --dry-run
python import_data.py --apply
```
For existing databases, take a full `mysqldump --single-transaction` backup first. Differing DB rows are reported and skipped by default (`--strict` restores rollback-on-conflict; `--reconcile` archives out-of-scope rows without deleting details or budgets).

### 3.3 Run Development Server or Docker
```powershell
# Local dev server
python app.py

# Production-style WSGI (Linux/Docker)
docker compose up --build
```
Health check: `GET /healthz` returns `{"status": "ok"}` (`200`) or `{"status": "unavailable"}` (`503`).

---

## 4. Testing, Linting & CI

- **CI (`.github/workflows/ci.yml`):** Targets `main`, `v2-complete-redesign`, and `fix-harden-and-finish` using `mysql:8.4`, running `ruff`, CSV validation, schema bootstrap/migration/import, the full `unittest` suite, and `pip-audit -r requirements-lock.txt`.
- **Run locally against isolated test DB:**
  ```powershell
  $env:APP_ENV='testing'; $env:MYSQL_DATABASE='yatrasetu_test'; python -m unittest discover -s tests -q
  ```
- **Run unit tests without MySQL:** Live-DB tests skip cleanly when MySQL is unreachable; fail-closed isolation (`tests/db_test_guard.py`) always refuses `yatrasetu_db` and non-test schemas.

---

## 5. Active Documentation & Archive

- **Active docs:**
  - [docs/IMAGE_CREDITS.md](docs/IMAGE_CREDITS.md) — Licensing, attribution, and web-resize log for all 283 active photos.
  - [docs/TEMPLE_EXCLUSIONS.md](docs/TEMPLE_EXCLUSIONS.md) — Excluded non-temple and reserved heritage records.
  - [docs/er_diagram_and_normalization.md](docs/er_diagram_and_normalization.md) — ER diagram & normalization analysis.
  - [docs/viva_prep.md](docs/viva_prep.md) — Updated 10-table / 300-temple DBMS viva guide.
  - [sql/data_dictionary.md](sql/data_dictionary.md) — Canonical 10-table column & constraint reference.
- **Historical phase audit & research logs:** Moved to `docs/archive/` (`NEW_30_DESTINATIONS_RESEARCH.md`, `PHASE3_*`, `PHASE4_*`, `PHASE5_*`, `PHASE6_*`).

---

## 6. Known Honest Limitations & Owner-Side Items

1. **Missing exterior photos (17 temples):** IDs `161, 188, 189, 190, 203, 205, 207, 209, 210, 286, 289, 341, 348, 363, 367, 374, 376` remain honestly pending fallback cards (no openly licensed verified exterior photos found on Wikimedia Commons; no statue-only or wrong-temple substitutions).
2. **Generic ASI primary URLs (32 temples):** Reduced from `40` to `32` with 8 live-verified deep official URLs; the remaining `32` await verified live monument-specific pages.
3. **Budget coverage (3 / 300 temples):** `9` verified origin-hub rows cover IDs `15, 16, 20`; `297` temples have no researched budgets yet (zero fabricated fares). Admins can add verified estimates via `/manage/budgets`.
4. **Owner-side production config:** Set persistent `SECRET_KEY`, non-root MySQL credentials, `ADMIN_USERNAME` / `ADMIN_PASSWORD_HASH`, `SMTP_*` (and optional Google/GitHub OAuth keys), HTTPS `APP_BASE_URL`, `SESSION_COOKIE_SECURE=1`, and `PRIVACY_*` values (especially `PRIVACY_CONTACT_EMAIL`) in `.env` before public launch.
