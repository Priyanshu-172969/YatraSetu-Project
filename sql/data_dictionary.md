# YatraSetu: Database Data Dictionary

Database: `yatrasetu_db` (or configured `MYSQL_DATABASE`)  
DBMS: MySQL Community Server (8.0+)  
Engine: InnoDB  
Default Character Set: `utf8mb4`  
Collation: `utf8mb4_unicode_ci`  

---

## 1. Table: `destination_core`
Stores primary geographical, municipal, and categorical classifications for all 50 destinations across India.

| Column Name | Data Type | Nullable | Key | Default | Description / Purpose |
|---|---|---|---|---|---|
| `destination_id` | `INT` | NO | Primary Key | `AUTO_INCREMENT` | Unique identifier for each destination. Supports explicit IDs during CSV import. |
| `place_name` | `VARCHAR(150)` | NO | None | None | Official name of the heritage monument, natural site, or pilgrimage location. |
| `locality_city` | `VARCHAR(150)` | NO | None | None | Immediate town, city, or municipal locality housing the destination. |
| `district` | `VARCHAR(100)` | NO | None | None | Administrative district of the destination. |
| `state_ut` | `VARCHAR(100)` | NO | None | None | State or Union Territory of the destination. |
| `category` | `VARCHAR(100)` | NO | None | None | Controlled tourism category (e.g., `Heritage`, `Religious/Pilgrimage`, `Wildlife`, `Beach/Coastal`). |

---

## 2. Table: `destination_details`
Stores descriptive travel logistics, visiting hours, official references, and operational guidelines in a strict 1:1 relationship with `destination_core`.

| Column Name | Data Type | Nullable | Key | Default | Description / Purpose |
|---|---|---|---|---|---|
| `destination_id` | `INT` | NO | Primary Key, Foreign Key | None | References `destination_core(destination_id)`. Enforces a strict 1:1 relationship (`ON DELETE CASCADE`, `ON UPDATE CASCADE`). |
| `description` | `TEXT` | NO | None | None | Historical, cultural, ecological, or geographical overview of the location. |
| `best_time_to_visit` | `VARCHAR(500)` | NO | None | None | Recommended seasonal window, weather advisory, or seasonal closure period. |
| `how_to_reach` | `TEXT` | NO | None | None | Transit gateways: nearest railway stations, airports, road routes, treks, or harbour ferries. |
| `major_attractions` | `TEXT` | NO | None | None | Key highlights, viewpoints, monuments, or trails at the site. |
| `entry_fee_text` | `VARCHAR(500)` | NO | None | None | Admission rules, ticketed vs free entry, safari/permit fees, and verification notices. |
| `opening_hours_text` | `VARCHAR(500)` | NO | None | None | Operational hours, weekly closures, seasonal openings, or authority confirmation advisories. |
| `primary_official_source_url` | `VARCHAR(500)` | NO | None | None | Authoritative government, tourism board, ASI, forest department, or UNESCO web address. |
| `supporting_source_urls` | `TEXT` | YES | None | `NULL` | Pipe-separated (`|`) secondary verified reference URLs. |
| `local_languages` | `VARCHAR(255)` | NO | None | None | Commonly spoken regional languages in the locality. |

---

## 3. Table: `budget_estimates`
Stores itemized indicative planning estimates across 3 departure hubs (`New Delhi`, `Kolkata`, `Bengaluru`) for all 50 destinations (150 records total).

| Column Name | Data Type | Nullable | Key / Constraint | Default | Description / Purpose |
|---|---|---|---|---|---|
| `budget_id` | `INT` | NO | Primary Key (Surrogate) | `AUTO_INCREMENT` | Surrogate unique identifier for each budget route estimate. |
| `destination_id` | `INT` | NO | Foreign Key, Candidate Key (`uq_dest_start_city`) | None | References `destination_core(destination_id)` (`ON DELETE CASCADE`, `ON UPDATE CASCADE`). |
| `starting_city` | `VARCHAR(100)` | NO | Candidate Key (`uq_dest_start_city`) | None | Departure hub (`Bengaluru`, `Kolkata`, `New Delhi`). Composite UNIQUE with `destination_id`. |
| `trip_duration_days` | `INT` | NO | `chk_budget_durations` (`>= 1`) | None | Planned total journey duration in days (including transit). |
| `accommodation_nights` | `INT` | NO | `chk_budget_durations` (`0 <= nights <= days`) | None | Number of destination lodging nights. |
| `transport_mode` | `VARCHAR(255)` | NO | None | None | Modeled transit mechanism (e.g., Economy rail/bus, economy air). |
| `transport_class` | `VARCHAR(255)` | NO | None | None | Indicative seat or berth class assumption (not a live quotation). |
| `target_travel_period` | `VARCHAR(255)` | NO | None | None | Seasonal pricing assumption window. |
| `long_distance_round_trip_cost_inr` | `DECIMAL(10,2)` | NO | `>= 0` | None | Modeled round-trip intercity transit allowance in INR. |
| `onward_transport_cost_inr` | `DECIMAL(10,2)` | NO | `>= 0` | None | Transfer allowance from terminus/airport to destination town in INR. |
| `local_transport_cost_inr` | `DECIMAL(10,2)` | NO | `>= 0` | None | Local commuting allowance (auto, taxi, bus, boat/ferry) in INR. |
| `accommodation_cost_inr` | `DECIMAL(10,2)` | NO | `>= 0` | None | Modeled lodging allowance across `accommodation_nights` in INR. |
| `food_and_water_cost_inr` | `DECIMAL(10,2)` | NO | `>= 0` | None | Modeled daily meals and hydration allowance in INR. |
| `entry_and_mandatory_fees_inr` | `DECIMAL(10,2)` | NO | `>= 0` | None | Monument tickets, park entry, ILP/PAP, or mandatory fees in INR. |
| `other_essential_cost_inr` | `DECIMAL(10,2)` | NO | `>= 0` | None | Essential incidentals allowance in INR. |
| `contingency_cost_inr` | `DECIMAL(10,2)` | NO | `>= 0` | None | Safety contingency buffer (~10% rounded) in INR. |
| `estimated_total_budget_inr` | `DECIMAL(10,2)` | NO | `chk_budget_total_exact_sum` | None | Controlled derived sum of all 8 cost components in INR, enforced at DB level via `CHECK`. |
| `calculation_methodology` | `TEXT` | NO | None | None | Transparent breakdown of allowances and assumptions. |
| `confidence_level` | `VARCHAR(100)` | NO | None | None | Explicit reliability rating (e.g., `Low (indicative planning estimate; live fares not verified)`). |
| `date_checked` | `DATE` | NO | None | None | ISO verification date (`YYYY-MM-DD`). |
| `data_status` | `VARCHAR(100)` | NO | None | None | Explicit prototype / indicative planning status. |
| `limitations` | `TEXT` | YES | None | `NULL` | Clear disclaimers on fare volatility, seasonal access, and non-quotation status. |
| `source_urls` | `TEXT` | YES | None | `NULL` | Reference links supporting tariff and official portal guidance. |

---

## 4. Table: `trip_plans`
Stores itineraries created in the public trip-planning workspace. *(Note: The 5-table schema intentionally omits a user-accounts table; itineraries are shared workspace plans rather than private user-owned records.)*

| Column Name | Data Type | Nullable | Key / Constraint | Default | Description / Purpose |
|---|---|---|---|---|---|
| `trip_id` | `INT` | NO | Primary Key | `AUTO_INCREMENT` | Unique identifier for the trip plan. |
| `trip_name` | `VARCHAR(150)` | NO | None | None | Itinerary title. |
| `starting_city` | `VARCHAR(100)` | NO | None | None | Departure hub. |
| `planned_duration_days` | `INT` | NO | `chk_trip_duration_range` (`1..90`) | None | Overall target trip duration in days. |
| `notes` | `TEXT` | YES | None | `NULL` | Itinerary objectives or reminders. |
| `created_at` | `TIMESTAMP` | NO | None | `CURRENT_TIMESTAMP` | Creation timestamp. |
| `updated_at` | `TIMESTAMP` | NO | None | `CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | Last update timestamp. |

---

## 5. Table: `trip_plan_destinations`
Associative junction table mapping destinations to trip plans in an ordered sequence (M:N relationship).

| Column Name | Data Type | Nullable | Key / Constraint | Default | Description / Purpose |
|---|---|---|---|---|---|
| `stop_id` | `INT` | NO | Primary Key (Surrogate) | `AUTO_INCREMENT` | Surrogate unique identifier for each itinerary stop. |
| `trip_id` | `INT` | NO | Foreign Key, Candidate Key (`uq_trip_visit_order`) | None | References `trip_plans(trip_id)` (`ON DELETE CASCADE`, `ON UPDATE CASCADE`). |
| `destination_id` | `INT` | NO | Foreign Key | None | References `destination_core(destination_id)` (`ON DELETE RESTRICT`, `ON UPDATE CASCADE`). |
| `visit_order` | `INT` | NO | Candidate Key (`uq_trip_visit_order`) | None | Ordered sequence position within a trip (`1, 2, 3...`). Unique with `trip_id`. |
| `planned_days` | `INT` | NO | `chk_stop_days_range` (`1..30`) | `1` | Days allocated specifically to this stop. |
| `stop_notes` | `TEXT` | YES | None | `NULL` | Stop-specific notes. |

---

## Referential Integrity & Constraint Summary
1. `destination_details.destination_id` &rarr; `destination_core.destination_id` (`ON DELETE CASCADE`)
2. `budget_estimates.destination_id` &rarr; `destination_core.destination_id` (`ON DELETE CASCADE`)
3. `trip_plan_destinations.trip_id` &rarr; `trip_plans.trip_id` (`ON DELETE CASCADE`)
4. `trip_plan_destinations.destination_id` &rarr; `destination_core.destination_id` (`ON DELETE RESTRICT`)
5. `budget_estimates` CHECK constraints (`chk_budget_durations`, `chk_budget_non_negative`, `chk_budget_total_exact_sum`) prevent negative values, lodging nights exceeding duration, or out-of-sync derived totals.
