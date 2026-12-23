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
