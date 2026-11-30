# YatraSetu: College Viva & Practical Examination Guide

This guide prepares you to explain **YatraSetu V2** (50 destinations, 150 indicative budget routes, 5-table MySQL schema, and protected admin workspace) during your DBMS practical examination and viva.

---

## 1. Project Overview & Architecture

### Q1: What is YatraSetu and what real-world problem does it solve?
**Answer:**
YatraSetu is an Indian Destination Explorer and Trip Planner. Domestic travellers in India often struggle to estimate trip budgets because transit costs vary dramatically by starting city (e.g., New Delhi vs. Kolkata vs. Bengaluru) and access logistics (permits, seasonal closures, island ferries) are scattered. YatraSetu unifies 50 curated Indian destinations across 28 States/UTs with 150 itemized 8-component indicative budget estimates and a MySQL-backed multi-stop itinerary planner.

### Q2: What is the architectural pattern of this project?
**Answer:**
YatraSetu follows a **3-Tier Client-Server Architecture**:
1. **Presentation Tier:** HTML5, Jinja2 templates, self-contained vanilla CSS3, and accessible vanilla JavaScript (zero external CDNs).
2. **Application Tier:** Python + Flask handling public discovery, budget comparisons, itinerary CRUD, CSRF validation, and server-side administrator authentication (`@admin_required`).
3. **Data Tier:** MySQL 8.0 Community Server storing data in 5 normalized InnoDB tables via parameterized queries (`mysql-connector-python`).

---

## 2. Database Design & Normalization

### Q3: How many tables exist in your database and what are their roles?
**Answer:**
Exactly **five tables**:
1. `destination_core`: Primary identity and geographic classification (`destination_id`, `place_name`, `locality_city`, `district`, `state_ut`, `category`).
2. `destination_details`: 1:1 companion table holding narrative overview, seasonal advice, transit gateways, entry/permit notices, hours, and verified official portals.
3. `budget_estimates`: 1:N table storing 150 indicative route budgets (50 destinations &times; 3 hubs: New Delhi, Kolkata, Bengaluru) with 8 cost components, methodology, confidence, verification date, and limitations.
4. `trip_plans`: Stores itinerary headers (`trip_id`, `trip_name`, `starting_city`, `planned_duration_days`, `notes`, timestamps).
5. `trip_plan_destinations`: Junction table modeling the M:N relationship between `trip_plans` and `destination_core`, tracking `visit_order`, `planned_days`, and `stop_notes`.

### Q4: Distinguish between Primary Keys and Candidate Keys in `budget_estimates` and `trip_plan_destinations`.
**Answer:**
Both tables use single-column surrogate auto-increment **Primary Keys** (`budget_id` and `stop_id`) for compact joins and simple row updates. Each also enforces a natural composite **Candidate Key** via a `UNIQUE` constraint:
- `budget_estimates`: `UNIQUE (destination_id, starting_city)` (`uq_dest_start_city`)
- `trip_plan_destinations`: `UNIQUE (trip_id, visit_order)` (`uq_trip_visit_order`)

### Q5: How do you address `estimated_total_budget_inr` in 3NF normalization analysis?
**Answer:**
`destination_core`, `destination_details`, `trip_plans`, and `trip_plan_destinations` strictly satisfy 3NF. In `budget_estimates`, `estimated_total_budget_inr` is a **controlled derived attribute** equal to the sum of the 8 itemized cost columns. Retaining it avoids repeated summation across 150+ rows during sorting and comparisons, and update anomalies are prevented at two layers:
1. **Database-level `CHECK` constraint (`chk_budget_total_exact_sum`)** in MySQL 8.0.
2. **Importer validation (`import_data.py`)** using exact `Decimal` arithmetic.

### Q6: What referential actions did you choose and why?
**Answer:**
- `trip_plans` &rarr; `trip_plan_destinations`: **`ON DELETE CASCADE`** cleans up stops automatically when a trip is deleted.
- `destination_core` &rarr; `trip_plan_destinations`: **`ON DELETE RESTRICT`** blocks deleting any destination currently referenced by an itinerary.
- `destination_core` &rarr; `destination_details` / `budget_estimates`: **`ON DELETE CASCADE`** cleans up detail and budget rows when an unreferenced destination is removed.

---

## 3. SQL, Transactions & Concurrency

### Q7: How do you prevent SQL Injection and race conditions?
**Answer:**
1. **SQL Injection:** All queries use `%s` parameterized placeholders with `cursor.execute(query, params)`.
2. **Race Conditions on Stop Ordering:** When adding, deleting, or moving itinerary stops, the application opens a single transaction (`get_db_cursor(commit=True)`) and acquires a row lock on the parent `trip_plans` row (`SELECT trip_id FROM trip_plans WHERE trip_id = %s FOR UPDATE`) before computing `MAX(visit_order) + 1` or resequencing stops.
3. **Educational SQL (`sql/sample_queries.sql`):** Demonstrates `INNER JOIN`, `LEFT JOIN`, 3-table joins, `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, `GROUP BY`, `HAVING`, `ORDER BY`, subqueries, and transaction-wrapped CRUD (`START TRANSACTION ... ROLLBACK`) so running sample scripts never corrupts live data.

---

## 4. Security, Admin Authentication & Data Importer

### Q8: How is the Manage interface secured without adding a 6th database table?
**Answer:**
To preserve the 5-table schema, single-administrator authentication uses environment-configured credentials (`ADMIN_USERNAME` and a Werkzeug `scrypt`/`pbkdf2:sha256` `ADMIN_PASSWORD_HASH` in `.env`) paired with signed server-side Flask sessions (`HttpOnly`, `SameSite=Lax`, 2-hour lifetime).
- **Fail-Closed:** If `ADMIN_USERNAME` or `ADMIN_PASSWORD_HASH` is missing, login is rejected.
- **Server-Side Enforcement:** `@admin_required` protects `/manage/destinations`, `/destinations/new`, `/destinations/<id>/edit`, and `/destinations/<id>/delete`. Unauthenticated GETs redirect to `/admin/login`; unauthenticated POSTs return HTTP `401`.
- **Session Fixation & Open Redirect Defense:** Successful login calls `session.clear()` before setting session flags, and `next` redirect targets are validated by `is_safe_redirect_url()`.
- **Trade-off:** Multi-user accounts and private per-user trip ownership are not supported without a 6th `users` table, so the public trip planner retains its shared workspace scope.

### Q9: How does `import_data.py` validate and safely import the 50-destination datasets?
**Answer:**
`import_data.py` supports `--validate-only`, `--dry-run`, and `--apply`:
- Strips UTF-8 BOM (`utf-8-sig`) and checks exact header columns (rejecting missing, extra, or reordered columns).
- Enforces 1:1 `destination_core` &harr; `destination_details` coverage and 1:3 origin coverage (`New Delhi`, `Kolkata`, `Bengaluru`) for all 50 destinations (150 budget rows).
- Validates controlled categories, HTTP/HTTPS URLs, ISO dates, non-negative costs, `accommodation_nights <= trip_duration_days`, and exact 8-component `Decimal` sums.
- Compares **all 22 meaningful fields** on existing budget rows and rolls back cleanly on any conflict instead of silently overwriting data.
