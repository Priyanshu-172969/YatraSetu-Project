# YatraSetu: ER Diagram, Relational Schema & Normalization Analysis

This document provides the formal Database Management System (DBMS) design analysis for **YatraSetu** (`yatrasetu_db`). It preserves the canonical **five-table relational schema**, distinguishes surrogate primary keys from natural candidate keys, and documents the controlled derived-value trade-off on `estimated_total_budget_inr`.

---

## 1. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    DESTINATION_CORE ||--|| DESTINATION_DETAILS : "has descriptive details (1:1)"
    DESTINATION_CORE ||--o{ BUDGET_ESTIMATES : "has cost estimates (1:N)"
    TRIP_PLANS ||--o{ TRIP_PLAN_DESTINATIONS : "contains stops (1:N)"
    DESTINATION_CORE ||--o{ TRIP_PLAN_DESTINATIONS : "is visited as (1:N)"

    DESTINATION_CORE {
        int destination_id PK "Auto Increment"
        varchar place_name "Destination Name"
        varchar locality_city "City/Town"
        varchar district "District"
        varchar state_ut "State or UT"
        varchar category "Controlled Category"
    }

    DESTINATION_DETAILS {
        int destination_id PK, FK "References destination_core"
        text description "Historical/cultural/ecological overview"
        varchar best_time_to_visit "Seasonal advisory"
        text how_to_reach "Transit gateways"
        text major_attractions "Key spots"
        varchar entry_fee_text "Ticket & permit rules"
        varchar opening_hours_text "Visiting hours"
        varchar primary_official_source_url "Official portal"
        text supporting_source_urls "Supporting URLs"
        varchar local_languages "Languages spoken"
    }

    BUDGET_ESTIMATES {
        int budget_id PK "Surrogate Auto Increment"
        int destination_id FK "Part of Candidate Key"
        varchar starting_city "Part of Candidate Key"
        int trip_duration_days "Trip duration (>=1)"
        int accommodation_nights "Hotel nights (<=duration)"
        varchar transport_mode "Rail/Bus/Air allowance"
        varchar transport_class "Class assumption"
        varchar target_travel_period "Season"
        decimal long_distance_round_trip_cost_inr "Component 1"
        decimal onward_transport_cost_inr "Component 2"
        decimal local_transport_cost_inr "Component 3"
        decimal accommodation_cost_inr "Component 4"
        decimal food_and_water_cost_inr "Component 5"
        decimal entry_and_mandatory_fees_inr "Component 6"
        decimal other_essential_cost_inr "Component 7"
        decimal contingency_cost_inr "Component 8"
        decimal estimated_total_budget_inr "Controlled Derived Sum"
        text calculation_methodology "Formulas & basis"
        varchar confidence_level "Data confidence"
        date date_checked "Verification date"
        varchar data_status "Indicative status"
        text limitations "Disclaimers"
        text source_urls "Tariff links"
    }

    TRIP_PLANS {
        int trip_id PK "Auto Increment"
        varchar trip_name "Trip title"
        varchar starting_city "Departure city"
        int planned_duration_days "Target duration (1..90)"
        text notes "Itinerary notes"
        timestamp created_at "Created timestamp"
        timestamp updated_at "Last updated"
    }

    TRIP_PLAN_DESTINATIONS {
        int stop_id PK "Surrogate Auto Increment"
        int trip_id FK "Part of Candidate Key"
        int destination_id FK "References destination_core"
        int visit_order "Part of Candidate Key"
        int planned_days "Stop stay (1..30)"
        text stop_notes "Stop-specific notes"
    }
```

---

## 2. Relational Schema (Primary Keys vs. Candidate Keys)

Primary Keys are **<u>bold and underlined</u>**, Foreign Keys are marked with `*`, and alternate natural Candidate Keys enforced by `UNIQUE` constraints are noted explicitly:

1. **`destination_core`** (**<u>`destination_id`</u>**, `place_name`, `locality_city`, `district`, `state_ut`, `category`)
2. **`destination_details`** (**<u>`destination_id`</u>**\*, `description`, `best_time_to_visit`, `how_to_reach`, `major_attractions`, `entry_fee_text`, `opening_hours_text`, `primary_official_source_url`, `supporting_source_urls`, `local_languages`)  
   - *Foreign Key:* `destination_id` &rarr; `destination_core(destination_id)`
3. **`budget_estimates`** (**<u>`budget_id`</u>**, `destination_id`\*, `starting_city`, `trip_duration_days`, `accommodation_nights`, `transport_mode`, `transport_class`, `target_travel_period`, `long_distance_round_trip_cost_inr`, `onward_transport_cost_inr`, `local_transport_cost_inr`, `accommodation_cost_inr`, `food_and_water_cost_inr`, `entry_and_mandatory_fees_inr`, `other_essential_cost_inr`, `contingency_cost_inr`, `estimated_total_budget_inr`, `calculation_methodology`, `confidence_level`, `date_checked`, `data_status`, `limitations`, `source_urls`)  
   - *Surrogate Primary Key:* `budget_id`
   - *Natural Composite Candidate Key (`uq_dest_start_city`):* (`destination_id`, `starting_city`)
   - *Foreign Key:* `destination_id` &rarr; `destination_core(destination_id)`
4. **`trip_plans`** (**<u>`trip_id`</u>**, `trip_name`, `starting_city`, `planned_duration_days`, `notes`, `created_at`, `updated_at`)
5. **`trip_plan_destinations`** (**<u>`stop_id`</u>**, `trip_id`\*, `destination_id`\*, `visit_order`, `planned_days`, `stop_notes`)  
   - *Surrogate Primary Key:* `stop_id`
   - *Natural Composite Candidate Key (`uq_trip_visit_order`):* (`trip_id`, `visit_order`)
   - *Foreign Keys:* `trip_id` &rarr; `trip_plans(trip_id)`, `destination_id` &rarr; `destination_core(destination_id)`

---

## 3. Functional Dependencies (FDs)

- **`destination_core`:** `destination_id` &rarr; `place_name, locality_city, district, state_ut, category`
- **`destination_details`:** `destination_id` &rarr; `description, best_time_to_visit, how_to_reach, major_attractions, entry_fee_text, opening_hours_text, primary_official_source_url, supporting_source_urls, local_languages`
- **`budget_estimates`:**
  - `budget_id` &harr; (`destination_id`, `starting_city`) &rarr; all route attributes
  - *Derived Dependency:* `(8 cost components)` &rarr; `estimated_total_budget_inr` (controlled derived sum)
- **`trip_plans`:** `trip_id` &rarr; `trip_name, starting_city, planned_duration_days, notes, created_at, updated_at`
- **`trip_plan_destinations`:**
  - `stop_id` &harr; (`trip_id`, `visit_order`) &rarr; `destination_id, planned_days, stop_notes`

---

## 4. Normalization Analysis & Controlled Derived-Data Trade-Off

### First Normal Form (1NF)
- Every column stores a single scalar SQL type (`INT`, `VARCHAR`, `DECIMAL`, `DATE`, `TIMESTAMP`, `TEXT`), with no repeating column groups or nested tables.
- **Verdict:** Satisfies **1NF**.

### Second Normal Form (2NF)
- Every table uses a single-column primary key (`destination_id`, `budget_id`, `trip_id`, `stop_id`), making partial dependencies on the PK impossible.
- Furthermore, with respect to the composite candidate keys (`(destination_id, starting_city)` in `budget_estimates` and `(trip_id, visit_order)` in `trip_plan_destinations`), all non-prime attributes depend on the **entire** composite candidate key rather than any proper subset (e.g., transit fare depends on both the origin hub and destination).
- **Verdict:** Satisfies **2NF**.

### Third Normal Form (3NF) & Derived-Data Redundancy
- `destination_core`, `destination_details`, `trip_plans`, and `trip_plan_destinations` satisfy **3NF** cleanly with no transitive dependencies among non-key attributes.
- **Controlled Derived Attribute in `budget_estimates`:** Strictly speaking, storing `estimated_total_budget_inr` alongside the 8 component columns introduces a controlled derived dependency (`(c1..c8) -> estimated_total_budget_inr`), which in pure textbook 3NF/BCNF theory is redundant derived data.
- **Why Retained & How Consistency Is Enforced:**
  1. **Query & Sort Performance:** Budget comparisons and multi-hub SQL queries sort and aggregate directly on `estimated_total_budget_inr` across 150+ rows without recomputing an 8-term expression everywhere.
  2. **Database-Level Integrity (`CHECK` Constraint):** MySQL 8.0 enforces `chk_budget_total_exact_sum`, rejecting any `INSERT` or `UPDATE` where `estimated_total_budget_inr` does not equal the exact `DECIMAL(10,2)` sum of all 8 components.
  3. **Importer Validation:** `import_data.py` verifies exact `Decimal` arithmetic prior to database writes and rejects mismatches as hard validation errors.

---

## 5. Authentication & Five-Table Preservation Trade-Off

- **Single-Admin Architecture:** YatraSetu V2 protects `/manage/destinations`, `/destinations/new`, `/destinations/<id>/edit`, and `/destinations/<id>/delete` using environment-configured credentials (`ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`) and signed server-side Flask sessions (`@admin_required`). This preserves the exact **5-table academic DBMS schema** without adding an extra `users` table.
- **Public Trip Scope & Multi-User Trade-Off:** Because the 5-table schema has no `users` table or `trip_plans.user_id` foreign key, saved itineraries in `trip_plans` remain in a shared public workspace. Supporting private, multi-user accounts or per-user trip ownership in a future V3 would require introducing a 6th `users` table (and a `user_id` FK on `trip_plans`), which is intentionally deferred to preserve the 5-table academic requirement.
