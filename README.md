# YatraSetu V2: An Indian Destination Explorer and Trip Planner

> **College DBMS Individual Academic Project (V2 Release)**  
> **Stack:** Python 3 (Flask), MySQL Community Server (8.0+), HTML5, Jinja2, Vanilla CSS3, Vanilla JavaScript, `mysql-connector-python`, `Werkzeug`  
> **Operating Environment:** Local Development (`127.0.0.1:5000` / MySQL `127.0.0.1:3306`)

---


## 1. Project Overview & Problem Statement

India offers extraordinary architectural, archaeological, spiritual, wildlife, and natural travel destinations, yet domestic travellers frequently face scattered logistics and unrealistic trip-cost guesswork:
1. **Origin-Dependent Tariffs:** Travel duration and transport allowances differ sharply depending on whether a trip starts in **New Delhi**, **Kolkata**, or **Bengaluru**.
2. **Fragmented Logistics:** Seasonal closures, entry/permit portals (ASI, state forest departments, Inner Line Permits, island ferries), and visiting hours are spread across separate authorities.
3. **Opaque Cost Models:** Commercial tour sites quote dynamic packages instead of transparent itemized baseline allowances.

**YatraSetu V2** addresses this with:
- **50 curated Indian destinations** across **28 States & Union Territories** and **10 controlled categories**.
- **50 matched descriptive & logistical profiles** with verified official government/tourism portals and uncertainty notices.
- **150 itemized indicative budget estimates** (50 destinations &times; 3 starting cities) across **8 cost components**, with explicit methodology, verification date, confidence level, limitations, and reference links.
- **Interactive Public Trip Planner** supporting multi-stop itinerary creation, stay-day allocation, duration over-allocation warnings, stop reordering, and gap-free resequencing.
- **Protected Administrative Workspace (`/manage/destinations`)** secured by environment-configured credentials, Werkzeug password hashing, signed Flask sessions, and server-side `@admin_required` authorization.

---

## 2. Database Architecture (Preserved 5-Table Design)

YatraSetu preserves its canonical **five-table MySQL InnoDB architecture**:
1. `destination_core` — Geographic identity and category (`destination_id` PK).
2. `destination_details` — 1:1 companion profile (`destination_id` PK & FK, `ON DELETE CASCADE`).
3. `budget_estimates` — 1:N itemized route costs (`budget_id` surrogate PK, `UNIQUE (destination_id, starting_city)` natural candidate key, `CHECK` constraints enforcing non-negative costs, valid nights/duration, and exact 8-component derived sum).
4. `trip_plans` — Saved itinerary headers (`trip_id` PK, `planned_duration_days` constrained `1..90`).
5. `trip_plan_destinations` — Ordered M:N junction table (`stop_id` surrogate PK, `UNIQUE (trip_id, visit_order)` candidate key, `ON DELETE CASCADE` from `trip_plans`, `ON DELETE RESTRICT` from `destination_core`).

### Public Trip Scope & Five-Table Auth Trade-Off
- To keep the exact 5-table schema without adding a 6th `users` table, administrator authentication uses environment-configured credentials (`ADMIN_USERNAME` and `ADMIN_PASSWORD_HASH`) with signed Flask sessions.
- Because `trip_plans` has no user-ownership foreign key, the Trip Planner operates as a shared public workspace rather than private per-user accounts. Supporting multi-user authentication and private trips in the future would require adding a 6th `users` table.

Detailed database documentation:
- **[sql/schema.sql](file:///sql/schema.sql)**
- **[sql/data_dictionary.md](file:///sql/data_dictionary.md)**
- **[sql/sample_queries.sql](file:///sql/sample_queries.sql)** *(Retained academic SQL demonstrations: `INNER JOIN`, `LEFT JOIN`, multi-table joins, `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, `GROUP BY`, `HAVING`, `ORDER BY`, subqueries, and transaction-wrapped `START TRANSACTION ... ROLLBACK` CRUD examples.)*
- **[docs/er_diagram_and_normalization.md](file:///docs/er_diagram_and_normalization.md)**
- **[docs/viva_prep.md](file:///docs/viva_prep.md)**
- **[docs/IMAGE_CREDITS.md](file:///docs/IMAGE_CREDITS.md)**

---

## 3. Application Navigation & Access Control

### Primary Navigation
- **Home (`/`)** — Photograph-led heritage hero, database-driven 4-point statistics grid, category discovery, and featured highlights.
- **Explore (`/destinations`)** — Searchable, filterable (State/UT & Category), and paginated 50-destination catalog.
- **Budgets (`/budgets`)** — Multi-hub indicative cost comparison across New Delhi, Kolkata, and Bengaluru with visual bars, all 8 cost components, confidence/limitations, and reference links. *(All budgets are clearly labeled: "Indicative planning estimate. Not a live fare quotation.")*
- **Trip Planner (`/trips`)** — Public itinerary builder with stop ordering, duration allocation warnings, and MySQL persistence.
- **Manage (`/admin/login` &rarr; `/manage/destinations`)** — Protected administrative catalog workspace.

> **Note on Removed Reports UI:** The former `/reports` web page and all navbar/footer Reports links have been completely removed (`/reports` returns HTTP `404`). Academic SQL query demonstrations remain preserved and safely transaction-wrapped in `sql/sample_queries.sql`.

### Access Matrix

| Feature | Public Visitor | Authenticated Admin |
|---|---|---|
| Home, Explore, Destination Details | Allowed | Allowed |
| Budget Comparison | Allowed | Allowed |
| Public Trip Planner | Allowed | Allowed |
| Manage Dashboard (`/manage/destinations`) | Redirects to `/admin/login` | Allowed |
| Create / Edit / Delete Destinations | Blocked (`302` GET / `401` POST) | Allowed (with CSRF) |

---

## 4. Environment Configuration & Admin Password Setup

1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Edit `.env` with your local MySQL credentials and a strong random `SECRET_KEY`.
3. Generate an administrator password hash (never store a plaintext password):
   ```powershell
   python generate_admin_hash.py
   ```
   Or generate inline with Werkzeug:
   ```powershell
   python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('ReplaceWithStrongPassword', method='scrypt'))"
   ```
4. Set `ADMIN_USERNAME` and `ADMIN_PASSWORD_HASH` in `.env`:
   ```env
   ADMIN_USERNAME=admin
   ADMIN_PASSWORD_HASH=scrypt:32768:8:1$...
   ```
   - **Fail-Closed Security:** YatraSetu never ships a default administrator password. If `ADMIN_USERNAME` or `ADMIN_PASSWORD_HASH` is unset, `/admin/login` rejects sign-in and displays a configuration notice.
   - **Session & Login Hardening:** CSRF tokens are enforced on login, logout, and all state-changing routes; login regenerates the session via `session.clear()`; `next` redirect targets are restricted to safe internal paths; process-local in-memory rate limiting throttles repeated failed login attempts; passwords are never logged.

---

## 5. Installation, Database Backup & Dataset Import

### Install Dependencies
```powershell
pip install -r requirements.txt
```

### Back Up Existing MySQL Database Before Migration
```powershell
mysqldump -h 127.0.0.1 -u root -p --single-transaction yatrasetu_db > yatrasetu_backup.sql
```
To restore from backup if needed:
```powershell
mysql -h 127.0.0.1 -u root -p yatrasetu_db < yatrasetu_backup.sql
```

### Initialize Schema & Verify Datasets
1. Initialize the configured `MYSQL_DATABASE` and 5 tables safely (never drops existing tables/data, and applies MySQL 8 `CHECK` constraints if missing):
   ```powershell
   python init_db.py
   ```
2. Validate CSV headers, cross-references, dates, URLs, categories, and exact 8-component arithmetic offline:
   ```powershell
   python import_data.py --validate-only
   ```
3. Preview database insertions and conflict checks without committing changes:
   ```powershell
   python import_data.py --dry-run
   ```
4. Commit new records atomically (idempotent; skips identical rows and rolls back on any conflict without overwriting existing data):
   ```powershell
   python import_data.py --apply
   ```

---

## 6. Running the Application & Automated Tests

### Run Local Development Server
```powershell
python app.py
```
Visit **`http://127.0.0.1:5000`**. To sign in as administrator, click **Manage** (or navigate to `/admin/login`), enter your configured `.env` credentials, and use the **Logout** button in the top navigation bar when finished.

### Run Automated Test Suite
```powershell
python -m unittest discover -s tests -v
```
The test suite contains **86 automated tests across 12 modules**:
- `test_admin_auth.py` — 16 mandatory authentication/authorization checks + over-allocation warning
- `test_importer_modes.py` — Strict CSV headers, negative/arithmetic rejection, `--dry-run`, all-field conflict checks, `init_db` dynamic DB handling
- `test_csv_validation.py` — 50 core / 50 details / 150 budgets verification, BOM, 3-city coverage, arithmetic, ISO dates
- `test_images_and_filters.py` — All 50 image mappings, local files, CC BY/CC BY-SA/CC0/Public Domain compliance, URL splitting
- `test_routes.py` — Core routes, 404/503 handlers, and `/reports` complete removal (`404`)
- `test_backend_fixes.py` — CSRF validation, safe pagination, trip/stop duration bounds
- `test_sql_schema.py` — 5-table DDL checks, InnoDB/utf8mb4, foreign keys, sample SQL coverage
- `test_trip_logic.py` — Stop resequencing, order swapping, referential delete guards
- `test_location_formatting.py` — Location deduplication filter
- `test_logo_integration.py` — Heritage emblem preservation, favicons, brand assets
- `test_final_refinements.py` — Stop edit modal, Add First Stop, budget pluralization, vector `logo.svg`
- `test_ui_refinements.py` — Datalist suggestions, URL validation, accessible modal markup, branded 400 page

---

## 7. Frontend Redesign (Uncommitted Work-In-Progress)

> **Status:** Complete and verified, but **not committed or pushed**. The working tree holds 19 modified frontend files (`2170 insertions(+), 802 deletions(-)`, 0 created, 0 deleted). `HEAD` is `f7acb76` ("Harden .gitignore: protect secrets and local artifacts").
>
> This section records exactly what changed in this round, how it was verified, and what still needs attention. No backend, database, SQL, CSV, `.env`, `static/images/*` or `tests/*` file was modified in this round.

### 7.1 Scope Compliance (proven, not assumed)

```
git status --short   → 19 modified files, all under templates/ and static/css|js
git diff --stat      → 19 files changed, 2170 insertions(+), 802 deletions(-)
untracked files      → none (0 created)
asset changes        → none (logo, emblem, all 50 destination photos untouched)
```

### 7.2 Design System Established

A single token layer now drives both the old and new UI. Values below are the **post-redesign** tokens; the previous `#d9531e` accent and `#6e7b8b` muted text were replaced because they failed WCAG 2.1 AA (4.5:1).

| Token | Value | Notes |
|---|---|---|
| `--color-primary` / `-light` / `-dark` | `#162844` / `#27416b` / `#0d192c` | Heritage navy |
| `--color-accent` | `#bd3e0a` | Terracotta; **5.44:1** on `#fff`, **5.09:1** on `#faf7f2`, **4.72:1** on `#f4eee4` |
| `--color-accent-hover` / `-bright` / `-soft` | `#9a3412` / `#d9531e` / `#fdf0e8` | Hover, bright call-to-action, tinted surface |
| `--color-saffron` / `-light` | `#e68a1e` / `#fde7c4` | Warm accents |
| `--bg-page` / `-surface` / `-sand` / `-muted` | `#faf7f2` / `#ffffff` / `#f4eee4` / `#efe8dc` | Ivory → sandstone surfaces |
| `--text-main` / `-muted` / `-subtle` | `#1d2633` / `#526071` / `#596575` | `--text-light` is now an **alias** for `--text-subtle` (5.55:1 on ivory) |
| `--font-display` / `--font-sans` | heritage serif + system sans | Fluid `clamp()` scale |
| `--container-max` | `1220px` | Content width |
| `--nav-height-offset` | `84px` | Used by `scroll-padding-top` |
| Z-index layers | `--z-base: 1` … `--z-skip: 300` | Single source of truth for stacking |
| Motion | `--dur-micro: 150ms`, `--dur-ui: 220ms`, `--dur-modal: 260ms`, `--dur-bar: 500ms`; `--ease-out` | Durations, not ad-hoc values |

### 7.3 Per-Screen Changes

**`templates/base.html`** — added a skip link → `#main-content`; `aria-expanded`/`aria-controls` on the primary nav with `Escape` and outside-click close; calm `.nav-manage-link` when logged out vs `.nav-cta` when signed in; `<h2 id="modalTitle">` so modals have a real heading; focus trapping and `data-blocked="true"` submit hiding on the edit-stop and delete-confirm modals; a global `[hidden] { display: none !important; }`; accessible `.needs-validation` error summaries.

**`templates/index.html`** — balanced `.hero-grid`/`.hero-card` with `@supports`-guarded gradient text; `.tabular-nums` statistics; balanced 5-card `.category-discovery-grid`; word-safe truncation; `loading="lazy"` + `decoding="async"` on below-the-fold imagery. Logo, emblem, all photos and the mock-data guards preserved.

**`templates/destinations/list.html`** — 1060px tablet breakpoint for the filter form; removable filter chips (pure Jinja); `16:10` card media; `.empty-state`; tabular pagination. The `<datalist id="destinationSuggestions">` was preserved.

**`templates/destinations/detail.html`** — responsive `16:9` hero with `fetchpriority="high"`; preserved `.detail-hero-media`, `.detail-img-credit` (artist/license/source from `image_metadata.json`) and the `.detail-hero-fallback`; added `.logistics-grid` and `.source-link-card` blocks.

**`templates/budgets/compare.html`** — added a `.budget-summary-banner`, a real **side-by-side 8-component comparison matrix table** (`.budget-matrix-wrap` with `tabindex="0"` and `<th scope="row">`), semantic `.confidence-badge--*` variants, `.tabular-nums`, and wider numeric bar columns. Every INR value, the pluralization rule, the assumption callout and the `None` guard were preserved; **no budget calculation or data was altered**.

**`templates/trips/list.html`, `detail.html`, `edit.html`** — added `.guide-steps`, `.allocation-meter` (`role="progressbar"` plus an over-allocation fill variant), `.stop-order-badge`, `.data-table--responsive` stacked cards below 720px, a unified `.btn-icon` (>= 36px touch targets), a working `#editStopModal` with `<h2 id="editStopModalTitle">`, and breadcrumbs. Removed stray leading whitespace in `trips/detail.html:1`.

**`templates/admin/login.html`, `destinations/manage.html`, `destinations/form.html`** — added `.auth-alert-inset`, a fixed header-banner contrast, a compact "50 photos • 50 budgeted" stat card, an active `.category-stat-chip.is-active` with `aria-current="true"`, a `.badge-danger` variant, `data-blocked="true"` on deletes blocked by active-trip stops, `.data-table--responsive`, breadcrumbs, and `data-url-type="http"` / `data-url-list="http"` validation.

**`templates/errors/{400,401,403,404,500,db_unavailable}.html`** — unified `.error-card`, `.error-icon-badge`, an `.error-detail-box` with `overflow-wrap: anywhere`, a `.db-steps-card` / `.db-code-block` pair for the database-unavailable page, and `[data-reload-page="true"]` replacing inline `onclick`.

**`static/css/style.css`** — +997 / net lines: new token block, component additions, responsive breakpoints (`720px` table stacking, `1060px` filter form), `@media (forced-colors: active)`, `@media (prefers-reduced-motion: reduce)`, and `.reveal-on-scroll` utility styles.

**`static/js/main.js`** — −/net refactor: one shared modal controller (focus trap, `Escape`, outside-click, focus restore), live form validation with `aria-invalid`/`aria-describedby` and an `aria-live` error summary, URL-scheme and numeric upper-bound checks, and no duplicate listeners. Zero inline `on*=` handlers remain.

### 7.4 Verification Actually Performed

| Check | Result |
|---|---|
| `python -m unittest discover -s tests -v` | **86 run · 84 passed · 2 failed · 0 errors** (~22s) — identical to the pre-edit baseline |
| Headless Chrome 159.0.8154.110 via CDP | **102/102 checks** across 17 screen states × 6 viewports (`320×640`, `375×812`, `414×896`, `768×1024`, `1280×800`, `1440×900`) |
| Console / JS errors / failed assets | 0 / 0 / 0 |
| Images decoded (`naturalWidth > 0`) | 318/318 |
| Horizontal overflow, `h1Count === 1`, skipped headings, unlabeled controls | 0 / 1 / 0 / 0 |
| Keyboard focus trap, modal `Escape` close, focus restore, `prefers-reduced-motion` (`1e-05s` in Chrome) | PASS |
| Inline `on*=` handlers / `\|safe` filters | 0 / 0 |
| Boundary + XSS probes | 23 HTTP 200 |
| `image_metadata.json` assets | 50/50 valid |
| Node DOM/URL probes | PASS |

**Test-module breakdown:** `test_admin_auth` (16 auth/authorization checks + over-allocation warning), `test_importer_modes` (strict headers, negative/arithmetic rejection, `--dry-run`, all-field conflict detection, dynamic DB handling), `test_csv_validation` (50/50/150 counts, BOM, 3-city coverage, arithmetic, ISO dates), `test_images_and_filters` (50 image mappings, licence compliance), `test_routes` (core routes, 404/503 handlers, `/reports` fully removed → 404), `test_backend_fixes` (CSRF, safe pagination, duration bounds), `test_sql_schema` (5-table DDL, InnoDB/utf8mb4, FKs), `test_trip_logic` (resequencing, order swap, referential guards), `test_location_formatting`, `test_logo_integration`, `test_final_refinements`, `test_ui_refinements`.

Dataset totals confirmed directly from the CSVs: **50** `destination_core`, **50** `destination_details`, **150** `budget_estimates`.

### 7.5 Issues That Still Need Tackling — Immediate Priority

| # | Issue | Why it matters | Action |
|---|---|---|---|
| **1** | **Local MySQL credentials are rejected.** `.env` sets `MYSQL_USER=root` with a local root password, but the local `MySQL80` service returns **Error 1045 (Access denied for 'root'@'localhost')**. | The app and 2 tests return **HTTP 503** (`db_unavailable.html`). This is the single thing blocking a real end-to-end run and a green suite. | Either set the correct root password in `.env`, or create a dedicated MySQL user and grant it on `yatrasetu_db`, then re-run `python init_db.py` and the test suite. **Do this first.** |
| **2** | **`tests/test_logo_integration.py` couples two tests to the live database.** They do not mock `check_db_connection`, so they hit the DB and 503 when auth fails. | Makes the suite flaky/environment-dependent; hides real regressions behind an infra failure. | Test-only fix: mock `app.check_db_connection` (and DB session) in those two tests, or mark them with a skip when MySQL is unreachable. This is a **test file change**, not a backend change — requires your explicit approval given the frontend-only rule. |
| **3** | **The 19 redesigned files are uncommitted** (working tree dirty, `HEAD` = `f7acb76`). | Work is at risk and not recoverable from the remote. | `git add <the 19 files>` → `git commit` → optionally `git push newrepo v2-complete-redesign:main`. Nothing has been pushed for this round. |

### 7.6 Known Limitations (documented, not silently "fixed")

These are **backend-behaviour** observations. They were left untouched per the frontend-only rule; each would need a backend change to resolve properly.

1. **Full-page redirects on trip mutations.** Stop add/move/update/delete return `302` rather than JSON. Functionally correct, but a JSON response would suit a future inline UI without a page reload.
2. **Pagination inconsistency.** `destination_list` hardcodes `per_page=9`, while `manage_destinations` renders all rows unpaginated.
3. **Live unmocked MySQL rendering not exercised.** Because of issue #1, end-to-end rendering against a real DB was not observed; the 102/102 browser checks were run against a mocked app. Re-run them once issue #1 is resolved.
4. **`tests/test_logo_integration.py` has no DB isolation.** See issue #2.

### 7.7 Re-Verification After Fixes

```powershell
# 1. Fix credentials in .env, then:
python init_db.py
python import_data.py --validate-only
python import_data.py --dry-run

# 2. Full suite — expect 86/86 after issue #2 is addressed
python -m unittest discover -s tests -v

# 3. Manual smoke: http://127.0.0.1:5000 → /destinations → /budgets → /trips → /admin/login
```

Evidence artifacts from this round (scratch, inside the teamwork conversation directory, not part of the repo): `FINAL_REPORT.md`, `GATE_RESULT.md` (Gate 1 and Gate 2 both PASS), and `SPEC.md`.
