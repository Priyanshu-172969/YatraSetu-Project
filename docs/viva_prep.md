# YatraSetu: College Viva & Practical Examination Guide

This guide prepares you to explain **YatraSetu** (300 active temples across 32 States/UTs, 10-table MySQL 8.x InnoDB schema, multi-user authentication, OAuth 2.0/OIDC, ownership-isolated itineraries, connection pooling, and protected admin workspace) during your DBMS practical examination and viva.

---

## 1. Project Overview & Architecture

### Q1: What is YatraSetu and what real-world problem does it solve?
**Answer:**
YatraSetu is a curated Temple Heritage Explorer and Private Trip Planner for Bharat. Domestic pilgrims and heritage travellers often struggle with scattered historical sources, unverified darshan logistics, and wildly different travel budgets depending on departure city (New Delhi, Kolkata, or Bengaluru). YatraSetu brings together **300 active temple records** across **32 States & Union Territories**, source-backed visitor guides, verified Wikimedia Commons photography with responsive WebP variants, indicative 8-component 3-hub budgets (for the 3 researched temples — zero fabricated fares), and private account-owned multi-stop itineraries.

### Q2: What is the architectural pattern of this project?
**Answer:**
YatraSetu follows a **3-Tier Client-Server Architecture**:
1. **Presentation Tier:** Server-rendered HTML5 + Jinja2 templates, a single unified vanilla CSS3 stylesheet (`static/css/style.css`), and progressive-enhancement vanilla JavaScript (`static/js/main.js`, `static/js/v3.js`) with zero external CDNs or JS frameworks.
2. **Application Tier:** Python 3.13 + Flask 3.1 organized into modular Blueprints (`public`, `auth`, `account`, `trips`, `admin`) and Services (`db_proxy`, `security`, `rate_limit`, `email_service`, `auth_helpers`, `oauth_service`, `catalog_service`). Served in production via WSGI (`wsgi.py` with `gunicorn` on Linux/Docker or `waitress` on Windows).
3. **Data Tier:** MySQL 8.4/8.0 Community Server using InnoDB tables, thread-safe `MySQLConnectionPool`, parameterized `%s` queries (`mysql-connector-python`), and `CHECK`/foreign-key constraints.

---

## 2. Database Design & Normalization (10 InnoDB Tables)

### Q3: How many tables exist in your database and what are their roles?
**Answer:**
Exactly **10 normalized InnoDB tables**:
1. `destination_core`: Active and archived temple records (`destination_id` permanent PK, independent `serial_no` public sequence 1–300, `place_name`, `locality_city`, `district`, `state_ut`, `category`, `is_active`, `phase`, `region_group`, `temple_tradition`, `exclusion_reason`).
2. `destination_details`: 1:1 companion holding historical overview, seasonal advice, transit gateways, major attractions, entry fees, opening hours, official primary/supporting source URLs, and local languages.
3. `budget_estimates`: 1:N table storing indicative origin-hub budgets with 8 itemized `DECIMAL(10,2)` cost columns, server-computed `estimated_total_budget_inr`, methodology, confidence level, verification date, status, limitations, and source URLs. Currently holds 9 verified rows covering 3 temples × 3 hubs (no fabricated estimates).
4. `users`: Registered traveller accounts (`user_id`, `display_name`, lowercased unique `email`, `pending_email`, Werkzeug scrypt `password_hash`, `email_verified`, `is_active`, `avatar_url`, `session_version`, timestamps).
5. `oauth_accounts`: External OAuth links (`provider` `google`/`github`, `provider_user_id`, verified email flags) with composite uniqueness constraints preventing account hijacking or duplicate provider bindings.
6. `auth_tokens`: Single-use expiring verification, password-reset, and email-change tokens stored **only as SHA-256 hex digests** (`token_hash`).
7. `saved_destinations`: M:N bookmarks table (`UNIQUE (user_id, destination_id)`).
8. `trip_plans`: Itinerary headers (`trip_id`, nullable `user_id` FK preserving legacy unassigned trips for admin governance, `trip_name`, `starting_city`, `planned_duration_days`, `notes`, timestamps).
9. `trip_plan_destinations`: Ordered M:N junction modeling itinerary stops (`stop_id`, `trip_id`, `destination_id`, `visit_order`, `planned_days`, `stop_notes`).
10. `rate_limits`: Shared persistent sliding-window throttling table storing **only SHA-256 hashed bucket keys** (`bucket_key`), hit counts, and expiration timestamps.

### Q4: Why is `serial_no` separate from `destination_id`?
**Answer:**
`destination_id` is the permanent internal primary key referenced by foreign keys (`destination_details`, `budget_estimates`, `saved_destinations`, `trip_plan_destinations`) and public URLs (`/destinations/<id>`). `serial_no` (1–300) is the public sequential catalogue order. Archiving a temple sets `is_active = 0` and `serial_no = NULL` (enforced by `CHECK (is_active = 0 OR (serial_no IS NOT NULL AND serial_no >= 1))`), so active numbering stays clean while foreign keys and URLs are never broken or renumbered.

### Q5: Distinguish between Primary Keys and Candidate Keys in `budget_estimates` and `trip_plan_destinations`.
**Answer:**
Both use single-column surrogate auto-increment **Primary Keys** (`budget_id`, `stop_id`) for compact joins and simple updates, plus composite **Candidate Keys** enforced by `UNIQUE` constraints:
- `budget_estimates`: `UNIQUE (destination_id, starting_city)` (`uq_dest_start_city`)
- `trip_plan_destinations`: `UNIQUE (trip_id, visit_order)` (`uq_trip_visit_order`)
- `oauth_accounts`: `UNIQUE (provider, provider_user_id)` and `UNIQUE (user_id, provider)`
- `saved_destinations`: `UNIQUE (user_id, destination_id)`

### Q6: How do you handle `estimated_total_budget_inr` under 3NF?
**Answer:**
`estimated_total_budget_inr` is a **controlled derived attribute** equal to the sum of the 8 itemized cost columns. Consistency is enforced at three independent layers:
1. **Admin server code (`blueprints/admin.py`):** Always computes the total using exact `Decimal` arithmetic and ignores any client-submitted total.
2. **Importer (`import_data.py`):** Validates exact `Decimal` sums before committing.
3. **Database constraint (`chk_budget_total_exact_sum`):** Rejects any row whose total differs from the sum of its 8 components.

### Q7: What referential actions (`ON DELETE`) did you choose and why?
**Answer:**
- `trip_plans` → `trip_plan_destinations`: **`ON DELETE CASCADE`** removes stops automatically when a trip is deleted.
- `destination_core` → `trip_plan_destinations`: **`ON DELETE RESTRICT`** prevents removing a destination still referenced by any itinerary; admin deletion also performs a soft **archive** (`is_active = 0`, `serial_no = NULL`) rather than a hard delete.
- `destination_core` → `destination_details` / `budget_estimates` / `saved_destinations`: **`ON DELETE CASCADE`**.
- `users` → `oauth_accounts` / `auth_tokens` / `saved_destinations` / `trip_plans`: **`ON DELETE CASCADE`** so account deletion cleanly purges all personal records.

---

## 3. SQL, Transactions, Pooling & Concurrency

### Q8: How do you optimize DB access, prevent SQL Injection, and prevent race conditions?
**Answer:**
1. **Connection Pooling (`db.py`):** Uses a thread-safe lazy `MySQLConnectionPool` (`pool_reset_session=True`) so requests reuse sockets instead of opening a TCP/MySQL handshake per query.
2. **SQL Injection & LIKE Escaping:** Every query uses `%s` parameterized placeholders. Search terms escape `\`, `%`, and `_` via `escape_like()` paired with `ESCAPE '\\'` so wildcards match literally.
3. **Concurrency & Locking:** Stop additions/resequencing, account limits (`MAX_TRIPS_PER_USER`, `MAX_STOPS_PER_TRIP`, `MAX_SAVED_PER_USER`), and email-verification token consumption run inside explicit transactions with `SELECT ... FOR UPDATE` row locks.
4. **Educational Script (`sql/sample_queries.sql`):** Database-agnostic (no hardcoded `USE`) and wraps CRUD demos inside `START TRANSACTION ... ROLLBACK` so running it never corrupts live records.

---

## 4. Authentication, Authorization & Security Hardening

### Q9: How are private accounts, admin access, and sessions separated?
**Answer:**
- **Traveller accounts (`users`):** Support Email/Password (Werkzeug scrypt hashing, zero enumeration on `/register` with equalized password hashing work and async mail dispatch), Google OIDC (PKCE S256), and GitHub OAuth. Never auto-link OAuth logins purely by email; linking/unlinking requires recent step-up re-authentication (`REAUTH_MAX_AGE_SECONDS`).
- **Session revocation:** `session_version` increments on password change, password reset, email change, or sign-out-all-devices. Every request verifies the session version against the DB.
- **Separate Admin Workspace:** Uses environment-configured `ADMIN_USERNAME` and `ADMIN_PASSWORD_HASH` — registering a traveller account never grants admin rights.
- **Ownership enforcement:** Every trip, stop, and saved-place route filters strictly by `user_id` on the server; cross-user access returns `404`. Admin archive-block messages show reference counts only, never other users' trip names.

### Q10: What application-layer security headers and protections are active?
**Answer:**
- **Strict CSP:** `script-src 'self'; style-src 'self'; font-src 'self'; object-src 'none'; frame-ancestors 'none'` (zero inline scripts or inline style attributes).
- **CSRF Protection:** Session-bound token verified with UTF-8 byte `hmac.compare_digest()` on all state-changing requests.
- **Rate Limiting:** MySQL-backed sliding-window buckets keyed by SHA-256 hash; login throttles by `email:IP`, `email` ceiling, and `IP` ceiling so one attacker IP cannot easily lock out a legitimate victim on another IP. Fails closed (`503`) in production if DB throttling storage is unavailable.
- **Fail-Fast Production Validation (`config.py`):** Refuses startup when `APP_ENV=production` if `SECRET_KEY` is weak/missing, `APP_BASE_URL` is not HTTPS, `MYSQL_USER` is `root`, `EMAIL_BACKEND=console`, or `PRIVACY_CONTACT_EMAIL` is unset.
- **Generic Error Handling:** Global handlers for `DatabaseConnectionError` (`503`), `DatabaseQueryError` (`500`), `400`, `401` (traveller vs admin wording), `403`, and `404` disclose zero stack traces, SQL errors, or credentials.

---

## 5. Safe Data Importer & Archiving

### Q11: How does `import_data.py` protect administrator edits?
**Answer:**
- Supports `--validate-only`, `--dry-run`, `--apply`, `--update-existing-details`, `--strict`, and `--reconcile`.
- By default, differing DB rows are **reported and skipped** while non-conflicting rows commit cleanly (`--strict` restores abort-and-rollback).
- Out-of-scope archiving runs **only** with an explicit `--reconcile` flag and **never deletes** `destination_details` or `budget_estimates` rows, preserving history and foreign keys.
