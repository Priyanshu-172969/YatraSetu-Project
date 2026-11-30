-- ============================================================================
-- YatraSetu: Canonical 5-Table Relational Schema (MySQL 8.0+ / InnoDB)
-- Database selection is handled dynamically by init_db.py via Config.MYSQL_DATABASE
-- (In MySQL Workbench, run: CREATE DATABASE IF NOT EXISTS yatrasetu_db; USE yatrasetu_db;)
-- ============================================================================

-- Table 1: destination_core
CREATE TABLE IF NOT EXISTS destination_core (
    destination_id INT AUTO_INCREMENT,
    place_name VARCHAR(150) NOT NULL,
    locality_city VARCHAR(150) NOT NULL,
    district VARCHAR(100) NOT NULL,
    state_ut VARCHAR(100) NOT NULL,
    category VARCHAR(100) NOT NULL,
    PRIMARY KEY (destination_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- Table 2: destination_details (Strict 1:1 with destination_core)
CREATE TABLE IF NOT EXISTS destination_details (
    destination_id INT NOT NULL,
    description TEXT NOT NULL,
    best_time_to_visit VARCHAR(500) NOT NULL,
    how_to_reach TEXT NOT NULL,
    major_attractions TEXT NOT NULL,
    entry_fee_text VARCHAR(500) NOT NULL,
    opening_hours_text VARCHAR(500) NOT NULL,
    primary_official_source_url VARCHAR(500) NOT NULL,
    supporting_source_urls TEXT,
    local_languages VARCHAR(255) NOT NULL,
    PRIMARY KEY (destination_id),
    CONSTRAINT fk_details_core
        FOREIGN KEY (destination_id)
        REFERENCES destination_core (destination_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- Table 3: budget_estimates (1:N with destination_core; controlled derived total enforced via CHECK)
CREATE TABLE IF NOT EXISTS budget_estimates (
    budget_id INT AUTO_INCREMENT,
    destination_id INT NOT NULL,
    starting_city VARCHAR(100) NOT NULL,
    trip_duration_days INT NOT NULL,
    accommodation_nights INT NOT NULL,
    transport_mode VARCHAR(255) NOT NULL,
    transport_class VARCHAR(255) NOT NULL,
    target_travel_period VARCHAR(255) NOT NULL,
    long_distance_round_trip_cost_inr DECIMAL(10, 2) NOT NULL,
    onward_transport_cost_inr DECIMAL(10, 2) NOT NULL,
    local_transport_cost_inr DECIMAL(10, 2) NOT NULL,
    accommodation_cost_inr DECIMAL(10, 2) NOT NULL,
    food_and_water_cost_inr DECIMAL(10, 2) NOT NULL,
    entry_and_mandatory_fees_inr DECIMAL(10, 2) NOT NULL,
    other_essential_cost_inr DECIMAL(10, 2) NOT NULL,
    contingency_cost_inr DECIMAL(10, 2) NOT NULL,
    estimated_total_budget_inr DECIMAL(10, 2) NOT NULL,
    calculation_methodology TEXT NOT NULL,
    confidence_level VARCHAR(100) NOT NULL,
    date_checked DATE NOT NULL,
    data_status VARCHAR(100) NOT NULL,
    limitations TEXT,
    source_urls TEXT,
    PRIMARY KEY (budget_id),
    CONSTRAINT uq_dest_start_city
        UNIQUE (destination_id, starting_city),
    CONSTRAINT fk_budget_core
        FOREIGN KEY (destination_id)
        REFERENCES destination_core (destination_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT chk_budget_durations
        CHECK (trip_duration_days >= 1 AND accommodation_nights >= 0 AND accommodation_nights <= trip_duration_days),
    CONSTRAINT chk_budget_non_negative
        CHECK (
            long_distance_round_trip_cost_inr >= 0 AND
            onward_transport_cost_inr >= 0 AND
            local_transport_cost_inr >= 0 AND
            accommodation_cost_inr >= 0 AND
            food_and_water_cost_inr >= 0 AND
            entry_and_mandatory_fees_inr >= 0 AND
            other_essential_cost_inr >= 0 AND
            contingency_cost_inr >= 0 AND
            estimated_total_budget_inr >= 0
        ),
    CONSTRAINT chk_budget_total_exact_sum
        CHECK (
            estimated_total_budget_inr = (
                long_distance_round_trip_cost_inr +
                onward_transport_cost_inr +
                local_transport_cost_inr +
                accommodation_cost_inr +
                food_and_water_cost_inr +
                entry_and_mandatory_fees_inr +
                other_essential_cost_inr +
                contingency_cost_inr
            )
        )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- Table 4: trip_plans
CREATE TABLE IF NOT EXISTS trip_plans (
    trip_id INT AUTO_INCREMENT,
    trip_name VARCHAR(150) NOT NULL,
    starting_city VARCHAR(100) NOT NULL,
    planned_duration_days INT NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (trip_id),
    CONSTRAINT chk_trip_duration_range
        CHECK (planned_duration_days >= 1 AND planned_duration_days <= 90)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- Table 5: trip_plan_destinations (M:N junction table)
CREATE TABLE IF NOT EXISTS trip_plan_destinations (
    stop_id INT AUTO_INCREMENT,
    trip_id INT NOT NULL,
    destination_id INT NOT NULL,
    visit_order INT NOT NULL,
    planned_days INT NOT NULL DEFAULT 1,
    stop_notes TEXT,
    PRIMARY KEY (stop_id),
    CONSTRAINT uq_trip_visit_order
        UNIQUE (trip_id, visit_order),
    CONSTRAINT fk_stop_trip
        FOREIGN KEY (trip_id)
        REFERENCES trip_plans (trip_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_stop_destination
        FOREIGN KEY (destination_id)
        REFERENCES destination_core (destination_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,
    CONSTRAINT chk_stop_days_range
        CHECK (planned_days >= 1 AND planned_days <= 30)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
