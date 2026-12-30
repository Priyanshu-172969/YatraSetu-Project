-- ============================================================================
-- YatraSetu: Sample SQL Queries for Educational Reference & DBMS Viva
-- Database: MySQL 8.0+ / 8.4+ (select your target database before running, e.g. via CLI or USE <your_db>;)
-- Covers: CRUD (transaction-safe), INNER/LEFT/Multi-Table JOINs,
--         COUNT/AVG/MIN/MAX/SUM, GROUP BY, HAVING, ORDER BY, Subqueries
-- NOTE: All DML examples (INSERT, UPDATE, DELETE) are wrapped inside explicit
--       START TRANSACTION ... ROLLBACK blocks so running this script does NOT
--       permanently mutate existing data.
-- ============================================================================

-- Select your target database before running, for example:
--   mysql -u <user> -p <database_name> < sql/sample_queries.sql


-- ----------------------------------------------------------------------------
-- 1. SAFE CRUD DEMONSTRATIONS (Transaction-Wrapped)
-- ----------------------------------------------------------------------------

-- [READ] Select all destinations ordered by State/UT and Place Name
SELECT destination_id, place_name, locality_city, state_ut, category
FROM destination_core
ORDER BY state_ut ASC, place_name ASC;

-- [READ with FILTER] Search destinations in a specific state
SELECT destination_id, place_name, locality_city, category
FROM destination_core
WHERE state_ut = 'Rajasthan'
ORDER BY place_name ASC;

-- [INSERT] Safely demonstrate multi-table INSERT across destination_core and destination_details
START TRANSACTION;
SET @demo_serial_no = (SELECT COALESCE(MAX(serial_no), 0) + 1 FROM destination_core WHERE is_active = 1);
INSERT INTO destination_core (
    serial_no, place_name, locality_city, district, state_ut,
    category, is_active, phase, region_group, temple_tradition
)
VALUES (
    @demo_serial_no, 'Demo Temple Site', 'Demo City', 'Demo District', 'Karnataka',
    'Historic Temple', 1, 'Phase 3: Southern India', 'Southern India', 'Hindu - Shaiva'
);
SET @demo_dest_id = LAST_INSERT_ID();

INSERT INTO destination_details (
    destination_id, description, best_time_to_visit, how_to_reach,
    major_attractions, entry_fee_text, opening_hours_text,
    primary_official_source_url, supporting_source_urls, local_languages
)
VALUES (
    @demo_dest_id,
    'Transaction-safe demonstration destination record.',
    'October to March',
    'Connected by state highway and regional railhead.',
    'Main courtyard, carved mandapa',
    'Verify current fees with state tourism authority.',
    'Verify current hours with state tourism authority.',
    'https://www.incredibleindia.gov.in/en',
    'https://asi.nic.in/',
    'Kannada, English, Hindi'
);
ROLLBACK;

-- [UPDATE] Safely demonstrate UPDATE on a transaction-scoped test trip plan
START TRANSACTION;
INSERT INTO trip_plans (trip_name, starting_city, planned_duration_days, notes)
VALUES ('Viva Demo Itinerary', 'Bengaluru', 4, 'Initial demo note.');

UPDATE trip_plans
SET planned_duration_days = 6,
    notes = 'Updated itinerary with extended cultural exploration.'
WHERE trip_id = LAST_INSERT_ID();
ROLLBACK;

-- [DELETE] Safely demonstrate cascading DELETE on a transaction-scoped test trip plan
START TRANSACTION;
INSERT INTO trip_plans (trip_name, starting_city, planned_duration_days, notes)
VALUES ('Viva Cascade Delete Demo', 'Kolkata', 3, 'Temporary row for delete test.');

DELETE FROM trip_plans
WHERE trip_id = LAST_INSERT_ID();
ROLLBACK;


-- ----------------------------------------------------------------------------
-- 2. JOINS (INNER JOIN, LEFT JOIN, MULTI-TABLE JOIN)
-- ----------------------------------------------------------------------------

-- [INNER JOIN] Combine core destination metadata with visitor logistics
SELECT
    c.destination_id,
    c.place_name,
    c.state_ut,
    c.category,
    d.best_time_to_visit,
    d.entry_fee_text,
    d.primary_official_source_url
FROM destination_core c
INNER JOIN destination_details d
    ON c.destination_id = d.destination_id
ORDER BY c.place_name ASC;

-- [MULTI-TABLE INNER JOIN across 3 tables] Ordered itinerary stops for a saved trip
SELECT
    t.trip_id,
    t.trip_name,
    t.starting_city AS trip_origin,
    s.visit_order,
    c.place_name AS stop_destination,
    c.state_ut,
    s.planned_days,
    s.stop_notes
FROM trip_plans t
INNER JOIN trip_plan_destinations s
    ON t.trip_id = s.trip_id
INNER JOIN destination_core c
    ON s.destination_id = c.destination_id
ORDER BY t.trip_id ASC, s.visit_order ASC;

-- [LEFT JOIN] List all destinations with both distinct trip count and total stop inclusions
SELECT
    c.destination_id,
    c.place_name,
    c.category,
    COUNT(DISTINCT s.trip_id) AS distinct_trip_count,
    COUNT(s.stop_id) AS total_stop_inclusions
FROM destination_core c
LEFT JOIN trip_plan_destinations s
    ON c.destination_id = s.destination_id
GROUP BY c.destination_id, c.place_name, c.category
ORDER BY distinct_trip_count DESC, c.place_name ASC;


-- ----------------------------------------------------------------------------
-- 3. AGGREGATES (COUNT, SUM, AVG, MIN, MAX) & GROUP BY
-- ----------------------------------------------------------------------------

-- [COUNT and GROUP BY] Total destinations per Category
SELECT
    category,
    COUNT(*) AS total_destinations
FROM destination_core
GROUP BY category
ORDER BY total_destinations DESC, category ASC;

-- [COUNT and GROUP BY] Total destinations per State / Union Territory
SELECT
    state_ut,
    COUNT(*) AS destination_count
FROM destination_core
GROUP BY state_ut
ORDER BY destination_count DESC, state_ut ASC;

-- [SUM and GROUP BY] Total allocated stop days vs planned duration per trip plan
SELECT
    t.trip_id,
    t.trip_name,
    t.planned_duration_days,
    COALESCE(SUM(s.planned_days), 0) AS total_allocated_stop_days,
    COUNT(s.stop_id) AS stop_count
FROM trip_plans t
LEFT JOIN trip_plan_destinations s
    ON t.trip_id = s.trip_id
GROUP BY t.trip_id, t.trip_name, t.planned_duration_days
ORDER BY t.trip_id ASC;

-- [AVG, MIN, MAX] Indicative budget statistics across all Starting Cities
SELECT
    starting_city,
    COUNT(*) AS total_routes_analyzed,
    ROUND(AVG(estimated_total_budget_inr), 2) AS avg_budget_inr,
    MIN(estimated_total_budget_inr) AS min_budget_inr,
    MAX(estimated_total_budget_inr) AS max_budget_inr,
    ROUND(AVG(long_distance_round_trip_cost_inr), 2) AS avg_transit_cost_inr,
    ROUND(AVG(accommodation_cost_inr), 2) AS avg_lodging_cost_inr
FROM budget_estimates
GROUP BY starting_city
ORDER BY avg_budget_inr ASC;


-- ----------------------------------------------------------------------------
-- 4. HAVING CLAUSE
-- ----------------------------------------------------------------------------

-- Categories containing more than 2 destinations
SELECT
    category,
    COUNT(*) AS count_in_category
FROM destination_core
GROUP BY category
HAVING COUNT(*) > 2
ORDER BY count_in_category DESC;

-- Starting hubs whose overall average indicative budget exceeds INR 7,000
SELECT
    starting_city,
    ROUND(AVG(estimated_total_budget_inr), 2) AS avg_city_budget
FROM budget_estimates
GROUP BY starting_city
HAVING AVG(estimated_total_budget_inr) > 7000
ORDER BY avg_city_budget DESC;


-- ----------------------------------------------------------------------------
-- 5. SUBQUERIES & MULTI-CITY COMPARISONS
-- ----------------------------------------------------------------------------

-- Correlated subquery: Routes whose indicative budget exceeds the average for their own starting city
SELECT
    c.place_name,
    c.state_ut,
    b.starting_city,
    b.estimated_total_budget_inr
FROM budget_estimates b
INNER JOIN destination_core c
    ON b.destination_id = c.destination_id
WHERE b.estimated_total_budget_inr > (
    SELECT AVG(b2.estimated_total_budget_inr)
    FROM budget_estimates b2
    WHERE b2.starting_city = b.starting_city
)
ORDER BY b.starting_city ASC, b.estimated_total_budget_inr DESC;

-- Subquery: Destinations not yet included in any saved trip plan
SELECT
    destination_id,
    place_name,
    state_ut,
    category
FROM destination_core
WHERE destination_id NOT IN (
    SELECT DISTINCT destination_id
    FROM trip_plan_destinations
)
ORDER BY place_name ASC;

-- Multi-hub comparison across New Delhi, Kolkata, and Bengaluru
SELECT
    c.place_name,
    b_delhi.estimated_total_budget_inr AS new_delhi_budget_inr,
    b_kol.estimated_total_budget_inr AS kolkata_budget_inr,
    b_blr.estimated_total_budget_inr AS bengaluru_budget_inr,
    (b_delhi.estimated_total_budget_inr - b_blr.estimated_total_budget_inr) AS delhi_minus_blr_diff
FROM destination_core c
INNER JOIN budget_estimates b_delhi
    ON c.destination_id = b_delhi.destination_id AND b_delhi.starting_city = 'New Delhi'
INNER JOIN budget_estimates b_kol
    ON c.destination_id = b_kol.destination_id AND b_kol.starting_city = 'Kolkata'
INNER JOIN budget_estimates b_blr
    ON c.destination_id = b_blr.destination_id AND b_blr.starting_city = 'Bengaluru'
ORDER BY c.place_name ASC;


-- ----------------------------------------------------------------------------
-- 6. THREE-TABLE JOINED CATALOG & BUDGET OVERVIEW
-- ----------------------------------------------------------------------------
SELECT
    c.place_name,
    c.state_ut,
    c.category,
    d.best_time_to_visit,
    b.starting_city,
    b.trip_duration_days,
    b.transport_mode,
    b.estimated_total_budget_inr,
    b.confidence_level
FROM destination_core c
INNER JOIN destination_details d
    ON c.destination_id = d.destination_id
INNER JOIN budget_estimates b
    ON c.destination_id = b.destination_id
ORDER BY c.place_name ASC, b.estimated_total_budget_inr ASC
LIMIT 15;
