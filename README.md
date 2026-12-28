# YatraSetu: Bharat Temple Heritage Platform (Phases 1–4 — 300 Active Temples)

> **Tagline:** Explore India. Plan Better. Travel Further.  
> **Stack:** Python 3.13 (Flask 3.1 Blueprints), MySQL Community Server 8.0+, Authlib (OAuth 2.0/OIDC), Jinja2, Vanilla CSS3, Vanilla JavaScript  
> **Branch:** `v2-complete-redesign`

---

## 1. What YatraSetu Delivers

YatraSetu is a research-backed **Temple Heritage Platform of Bharat** covering **300 active CSV temples** across **Phases 1–4** (32 States/UTs) with an independent sequential **`serial_no` (1–300)** catalogue number alongside permanent **`destination_id`** primary keys.

- **Active 300-Temple Catalog (`serial_no` 1–300):**
  - **Phase 1: Northern India (`serial_no` 1–70, `destination_id` `15, 16, 20, 72, 81–146`):** **70 verified temples** across 8 States/UTs (UP, Delhi, Punjab, Haryana, Rajasthan, Himachal Pradesh, Uttarakhand, Jammu & Kashmir; West Bengal excluded from Phase 1).
  - **Phase 2: Central, Maharashtra, Islands & Northeast (`serial_no` 71–140, `destination_id` `147–216`):** **70 temples** across Madhya Pradesh (12), Chhattisgarh (10), Maharashtra (18), Andaman & Nicobar Islands (4), Assam (11), Arunachal Pradesh (2), Meghalaya (2), Manipur (5), Sikkim (2), and Tripura (4). Lakshadweep, Nicobar, Mizoram, and Nagaland were independently audited — zero mosques/churches/monasteries were misclassified (see [docs/TEMPLE_EXCLUSIONS.md](docs/TEMPLE_EXCLUSIONS.md)).
  - **Phase 3: Southern India (`serial_no` 141–210, `destination_id` `217–286`):** **70 verified temples** across Andhra Pradesh (13), Telangana (12), Karnataka (14), Kerala (11), Tamil Nadu (14), and Puducherry (6 — incl. Karaikal & Mahe). Full research log: [docs/PHASE3_SOUTHERN_TEMPLE_RESEARCH.md](docs/PHASE3_SOUTHERN_TEMPLE_RESEARCH.md).
  - **Phase 4: Miscellaneous & West Bengal (`serial_no` 211–300, `destination_id` `287–376`):** **90 verified Hindu temples** featuring comprehensive West Bengal coverage (40) alongside Odisha (11), Jharkhand (7), Bihar (5), Gujarat (7), Goa (6), Rajasthan (4), Haryana (1), Punjab (2), Assam (5), Nagaland (1), and Dadra & Nagar Haveli and Daman & Diu (1). Full research log: [docs/PHASE4_WEST_BENGAL_AND_MISCELLANEOUS_RESEARCH.md](docs/PHASE4_WEST_BENGAL_AND_MISCELLANEOUS_RESEARCH.md). *(Note: Phases 3 & 4 CSVs passed `--validate-only` and rolled-back `--dry-run`; local MySQL currently holds 140 Phase 1–2 rows awaiting approval for `import_data.py --apply`.)*
  - **Independent `serial_no` System:** Public sequential numbering (`1–300`, `UNIQUE`, `CHECK` enforced on active rows, `NULL` allowed only for inactive archived rows) orders catalogue views (`ORDER BY serial_no ASC`), while `destination_id` remains unchanged for URLs, saved places, trips, and budget foreign keys.
  - **Images & Budgets:** **283 / 300** verified Wikimedia Commons photographs (updated through the Phase 5 master audit and Phase 6 quality closure) with `400px`/`800px` WebP responsive variants and complete `license_url` metadata documented in [docs/IMAGE_CREDITS.md](docs/IMAGE_CREDITS.md) and [docs/PHASE6_QUALITY_CLOSURE_REPORT.md](docs/PHASE6_QUALITY_CLOSURE_REPORT.md) (**17** pending verified free-licensed exterior photos render clean fallback cards; zero unrelated substitutes). **9** preserved indicative budget routes remain for IDs `15, 16, 20` — zero fabricated fares for unbudgeted temples.
  - **Phase 5 & Phase 6 Quality Audits (Not Expansions):** Phase 5 audited all 300 images and detail records ([docs/PHASE5_IMAGE_AUDIT.md](docs/PHASE5_IMAGE_AUDIT.md), [docs/PHASE5_DESTINATION_DETAIL_AUDIT.md](docs/PHASE5_DESTINATION_DETAIL_AUDIT.md), [docs/PHASE5_CORRECTIONS_AND_SOURCES.md](docs/PHASE5_CORRECTIONS_AND_SOURCES.md)); Phase 6 closed remaining licence metadata gaps (`0` empty `license_url`), removed 8 dead `404`/`401`/`500` primary URLs, upgraded `259`/`290`/`375`, and recorded remaining unresolved items honestly in [docs/PHASE6_QUALITY_CLOSURE_REPORT.md](docs/PHASE6_QUALITY_CLOSURE_REPORT.md). Active catalogue remains strictly **300** temples across **32 / 36** States/UTs (Mizoram, Ladakh, Chandigarh, Lakshadweep deferred).
- **Separate Non-Destructive Archives:**
  - `data/future_phases/`: **21 future-phase temples**, **21 researched details**, **33 budget rows**, and **21 image metadata/variant entries** retained for later regional expansions.
  - `data/excluded_destinations.csv`, `data/excluded_budget_estimates.csv`, and [docs/TEMPLE_EXCLUSIONS.md](docs/TEMPLE_EXCLUSIONS.md): **55 excluded/borderline non-temple records** and **108 archived budget rows**.
- **Dark-Toned Bottle Green, Bone & Vermillion Heritage Identity:**
  - Full-bleed dark Bottle Green (`#0a1b13` / `#0e241a` / `#122e21`) editorial atmosphere, crisp Bone typography/hairlines (`#f5f0e3` / `#eae2ce`), and restrained Vermillion focal accents (`#be3518` / `#f37252`) — WCAG AA verified.
  - **Original Reelipse-Inspired Destination Orbit** (`#destinationOrbit`): interactive photograph-led elliptical orbit with pointer drag, touch swipe, Prev/Next buttons, `ArrowLeft`/`ArrowRight` keyboard controls, explicit Pause/Resume toggle, hover/focus pause, and `prefers-reduced-motion` support (zero external animation libraries).
  - **7 Curated Collections** (`/collections`, `/collections/<slug>`) including *Underrated Heritage & Regional Wonders*.
  - **Regional India Explorers** across all **32 / 36** represented States & UTs (`Mizoram`, `Ladakh`, `Chandigarh`, and `Lakshadweep` not yet included).
  - Enhanced **Destination Explorer** (`/destinations`) with Search, Region, State/UT, Category filters, removable filter chips, scroll-position restoration, and bookmarking.
  - **Data Transparency & Accessible FAQ** sections, plus `/privacy`, `/terms`, `/robots.txt`, `/sitemap.xml`, and `1200×630` Open Graph preview (`static/images/og-preview.png`).
- **Multi-User Authentication (Three Official Methods):**
  1. **Email & Password** (`/register`, `/login`, `/verify-email`, `/forgot-password`, `/reset-password/<token>`) with Werkzeug scrypt hashing, SHA-256 hashed single-use expiring tokens, zero account enumeration, and DB `session_version` revocation.
  2. **Google OAuth 2.0 / OIDC** (`/auth/google`, PKCE S256, state + verified email check, via Authlib).
  3. **GitHub OAuth** (`/auth/github`, state + private verified primary email handling via Authlib).
  - *Honest unconfigured state:* No fake OAuth buttons or pretended email delivery. Unconfigured providers show clear setup notices until real credentials are provided in `.env`.
- **Personal Account & Ownership Isolation (`/account*`, `/trips*`):**
  - Dashboard with live DB metrics (`/account`), My Trips & planning history (`/account/trips`), Saved Destinations (`/account/saved` with optimistic heart toggle + failure rollback), Profile & connected OAuth linking/unlinking (`/account/profile`), Security/password & sign-out-all-devices (`/account/security`), and transactional account deletion (`/account/delete`).
  - Strict owner isolation: every trip/stop/saved route verifies `user_id` on the server; cross-user requests return `404` (`302 /login` for guests on GET, `401` on POST).
- **Separate Protected Admin Workspace:**
  - Environment-configured credentials (`ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`) strictly independent from traveller accounts.
  - Hidden from ordinary logged-out primary navigation; accessible at `/admin/login` → `/manage/destinations`.
  - New **Legacy Unassigned Trips Governance** (`/manage/legacy-trips`) isolates pre-V3 `user_id IS NULL` itineraries exclusively for administrators.
- **Complete Security Hardening (including Phase 4 Remediation):**
  - Strict `Content-Security-Policy` (`script-src 'self'`, `style-src 'self'`, zero `'unsafe-inline'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cache-Control: no-store` on sensitive routes.
  - Persistent MySQL-backed sliding-window rate limiter (`rate_limits` table storing SHA-256 hashed keys only) that **fails closed (503)** instead of silently falling back to memory outside testing/explicit dev opt-in, plus `ipaddress`-validated `TRUSTED_PROXY_COUNT` client IP extraction.
  - `APP_ENV=production` fail-fast validation rejecting missing, short (<32 char), or placeholder `SECRET_KEY` and forcing `DEBUG=False`.
  - Non-enumerating `/register` response (identical HTTP status, redirect, and flash across duplicate, new, unconfigured-SMTP, and failed-SMTP outcomes), `GET` confirmation + CSRF-protected `POST` atomic email verification consumption, and `503` (not `/login` redirect) when DB fails during authenticated session lookup.
  - Zero raw DB/host/port/env-var details in public error pages (`503`, `400`, `500`), flashes, or FAQs; server-side pagination (`per_page=20`) on `/manage/destinations`.
  - Full modular Blueprints (`blueprints/`) and Services (`services/`) architecture plus GitHub Actions CI workflow at `.github/workflows/ci.yml` configured with `MYSQL_*` database environment variables matching `config.py`.

---

## 2. Architecture & Database Schema (10 InnoDB Tables)

```
app.py                      # App factory, CSRF, security headers, endpoint bindings
config.py                   # Full env configuration (MySQL, Auth, OAuth, SMTP, Proxy)
db.py                       # Parameterized MySQL connector & transaction context manager
init_db.py / migrate_db.py  # Safe additive initialization & idempotent V2->V3 migration
services/
  db_proxy.py               # Patch-friendly DB delegation for unittest + live MySQL
  security.py               # Password policy, scrypt, token hashing, CSP/headers, URL safety
  rate_limit.py             # Persistent MySQL rate limiter (+ memory fallback in tests)
  email_service.py          # SMTP TLS/SSL sender (honest unconfigured mode)
  auth_helpers.py           # Independent user (session_version) & admin decorators
  oauth_service.py          # Official Authlib Google OIDC (PKCE) & GitHub OAuth
  catalog_service.py        # Regions, curated collections, factual FAQs
blueprints/
  public.py                 # Home, Explore, Detail, Collections, Budgets, Legal, SEO
  auth.py                   # Register, Login, Verify, Reset, Google/GitHub OAuth, Link/Unlink
  account.py                # Dashboard, My Trips, Saved, Profile, Security, Delete
  trips.py                  # Guest preview (/trips) & owner-scoped CRUD/stop operations
  admin.py                  # Admin auth, Destination CRUD, Legacy Unassigned Trips
sql/
  schema.sql                # Canonical V3 10-table schema (non-destructive)
  migrations/v3_001_multi_user_auth.sql
  data_dictionary.md
```

**Tables:** `destination_core` (300 CSV rows across Phases 1–4; 140 currently applied in local MySQL), `destination_details` (300 CSV rows; 140 in local MySQL), `budget_estimates` (9 preserved Phase 1 rows, `CHECK`-enforced 8-component sum), `users`, `oauth_accounts`, `auth_tokens`, `saved_destinations`, `trip_plans` (nullable `user_id` FK preserving legacy trips), `trip_plan_destinations`, `rate_limits`.

See **[docs/er_diagram_and_normalization.md](docs/er_diagram_and_normalization.md)** and **[sql/data_dictionary.md](sql/data_dictionary.md)**.

---

## 3. Setup & Configuration Guide

### 3.1 Install Dependencies
```powershell
pip install -r requirements.txt
```

### 3.2 Configure `.env`
```powershell
Copy-Item .env.example .env
```
Fill in:
1. **Flask Secret Key:**
   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
   Set `SECRET_KEY=<generated>` and `APP_BASE_URL=http://127.0.0.1:5000` (or your HTTPS production domain).
2. **MySQL Credentials:** `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`.
3. **Administrator Credentials:**
   ```powershell
   python generate_admin_hash.py
   ```
   Set `ADMIN_USERNAME` and `ADMIN_PASSWORD_HASH` in `.env` (fail-closed if omitted).
4. **Google OAuth 2.0 (Optional — activates Google sign-in button):**
   - In Google Cloud Console → APIs & Services → Credentials → Create **OAuth 2.0 Client ID** (Web Application).
   - Authorized Redirect URI: `<APP_BASE_URL>/auth/google/callback` (e.g., `http://127.0.0.1:5000/auth/google/callback`).
   - Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` (and optionally `GOOGLE_REDIRECT_URI`).
5. **GitHub OAuth (Optional — activates GitHub sign-in button):**
   - In GitHub Settings → Developer Settings → **OAuth Apps** → New OAuth App.
   - Authorization Callback URL: `<APP_BASE_URL>/auth/github/callback`.
   - Set `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` (and optionally `GITHUB_REDIRECT_URI`).
6. **Catalog Sign-In Gate (`LOGIN_REQUIRED_FOR_CATALOG`):**
   - Defaults to `1` (`True`): guests see the public landing page on `/`, while `/discover`, `/destinations`, `/budgets`, `/collections`, and `/trips` require signing in (or a valid administrator session).
   - Because `REQUIRE_EMAIL_VERIFICATION` also defaults to `1`, choose one option so newly registered users can actually sign in:
     - **Real email (recommended / required for `APP_ENV=production`):** Set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, and `SMTP_USE_TLS=1` in `.env` (never commit `.env` or write credentials into code).
     - **Local demo only (non-production):** Set `REQUIRE_EMAIL_VERIFICATION=0` in `.env` so local demo accounts can sign in immediately without SMTP while honestly remaining marked unverified.
   - To restore public guest browsing of the catalog, set `LOGIN_REQUIRED_FOR_CATALOG=0`.
7. **SMTP Email Delivery (Optional in dev — required for live verification/reset emails):**
   - Set `SMTP_HOST`, `SMTP_PORT` (`587` TLS / `465` SSL), `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, `SMTP_USE_TLS=1`.
   - Note: While SMTP is unconfigured in local dev, accounts remain pending-verification honestly (no fake email claims).

### 3.3 Back Up, Initialize & Migrate Database
```powershell
# Always back up first on existing databases:
mysqldump -h 127.0.0.1 -u root -p --single-transaction yatrasetu_db > yatrasetu_backup.sql

# Fresh DB initialization:
python init_db.py
python import_data.py --validate-only
python import_data.py --dry-run
python import_data.py --apply

# Upgrading existing V2 (5-table) -> V3 (10-table) safely:
python migrate_db.py --dry-run
python migrate_db.py --apply
python migrate_db.py --verify
```

### 3.4 Run Locally
```powershell
python app.py
# Visit http://127.0.0.1:5000
# Admin workspace: http://127.0.0.1:5000/admin/login
```

### 3.5 Production Deployment Notes
- Run behind a WSGI server (e.g., Gunicorn or Waitress) with HTTPS termination — never `app.run(debug=True)`.
- Set `FLASK_DEBUG=0`, `SESSION_COOKIE_SECURE=1`, a persistent 64-char `SECRET_KEY`, and accurate `TRUSTED_PROXY_COUNT` (e.g. `1` behind Nginx/Caddy/Railway).
- Use a dedicated least-privilege MySQL user (not `root`).
- Run `pip-audit` prior to public launch.

---

## 4. Verification Results

- **CSV Validation (`python import_data.py --validate-only`):** Passed — `300 destinations, 300 details, 9 budget estimates`.
- **Unit + Live MySQL Integration Suite:** `python -m unittest discover -s tests -q` → **175 tests, OK** (incl. Phase 5 and Phase 6 deterministic regression suites; see [docs/PHASE6_QUALITY_CLOSURE_REPORT.md](docs/PHASE6_QUALITY_CLOSURE_REPORT.md) for full CI/local breakdown).
- **Local vs CI Database Separation:** GitHub Actions CI runs `init_db.py`, `migrate_db.py --apply`, and `import_data.py --apply` against an **isolated temporary MySQL 8.0 container**. The user's **local MySQL database** was NOT modified in Phases 3–6 and remains at `140` active Phase 1–2 rows pending an explicit backup and controlled upsert.
- **CSV & Local MySQL Verification (80-Destination Catalog):**
  - `python import_data.py --validate-only` → **PASSED** (`80` destinations, `80` details, `150` budget estimates; honest warning that IDs 51–80 have no indicative budget estimates yet).
  - `python migrate_db.py --verify` (local `yatrasetu_db`, MySQL 8.0) → **PASSED** (`10` InnoDB tables, `destination_core`: `80`, `destination_details`: `80`, `budget_estimates`: `150`, `trip_plans` ownership FK/index ready).
  - `python import_data.py --dry-run` → **PASSED** (`Skipped 80` core, `Skipped 80` details, `Skipped 150` budgets, `Rejected 0`).
  - `static/images/destinations/image_metadata.json` → **80 / 80** entries verified with `0` missing local image files (credits in `docs/IMAGE_CREDITS.md`).
- **Previous Headless Chrome CDP QA (historical V3 redesign pass, not re-run in this patch):** **116 checks, 0 failures, 10 screenshots** across `320×640`, `375×812`, `414×896`, `768×1024`, `1024×768`, `1280×800`, and `1440×900` covering public + authenticated pages, register terms-checkbox guard, password visibility toggle, live optimistic Save/Unsave heart toggle, mobile nav `Escape` dismissal, `prefers-reduced-motion` (`1e-05s`), zero horizontal overflow, zero broken images, zero unlabeled controls, and CSP-safe bar-width hydration.
- **Security Check (`/complete-security-check`):** Private detailed report stored at gitignored `scratch/security/AUDIT.md` — **0 Critical / 0 High** code issues open; pending external credentials & runtime items documented transparently.

---

## 5. Honest Limitations & Pending Configuration
1. **GitHub Actions CI Remote Run Pending:** `.github/workflows/ci.yml` has been updated locally from `DB_*` to `MYSQL_*` to match `config.py`. Remote CI will only execute after you review, commit, and push.
2. **External OAuth Credentials Pending:** Google & GitHub OAuth integrations are implemented via Authlib and unit-tested, but live browser sign-in requires configuring real `GOOGLE_*` / `GITHUB_*` credentials in `.env`.
3. **SMTP Credentials Pending:** Email verification, email change, and password reset flows are implemented and token-tested; real outbound delivery requires configuring `SMTP_*` variables.
4. **`pip-audit` Not Installed Locally:** Dependency CVE scanning runs as an advisory step in CI; it could not be executed locally without installing extra tooling.
5. **Reference MCP Limitations:** `frontend-suggestions-react-bits` MCP was used during the earlier redesign; `frontend-orchestrator` and `frontend-suggestions-motionsites` MCP servers were not connected in that session.
6. **Pre-Launch Hardening Opportunities:** Consider adding CAPTCHA/Turnstile on public auth forms and a pinned dependency lockfile before large-scale public traffic.
