-- ============================================================================
-- YatraSetu V3: Canonical Multi-User Relational Schema (MySQL 8.0+ / InnoDB)
-- Database selection is handled dynamically by init_db.py via Config.MYSQL_DATABASE
-- (In MySQL Workbench, run: CREATE DATABASE IF NOT EXISTS yatrasetu_db; USE yatrasetu_db;)
-- Non-destructive additive DDL (preserves existing databases, tables, and rows).
-- ============================================================================

-- Table 1: destination_core (Public Temple Heritage Catalog)
CREATE TABLE IF NOT EXISTS destination_core (
    destination_id INT AUTO_INCREMENT,
    serial_no INT NULL,
    place_name VARCHAR(150) NOT NULL,
    locality_city VARCHAR(150) NOT NULL,
    district VARCHAR(100) NOT NULL,
    state_ut VARCHAR(100) NOT NULL,
    category VARCHAR(100) NOT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    phase VARCHAR(80) NOT NULL DEFAULT 'Phase 1: Northern India',
    region_group VARCHAR(80) NOT NULL DEFAULT 'Northern India',
    temple_tradition VARCHAR(80) NULL,
    exclusion_reason VARCHAR(500) NULL,
    PRIMARY KEY (destination_id),
    CONSTRAINT uq_destination_core_serial_no
        UNIQUE (serial_no),
    INDEX idx_dest_active_phase (is_active, phase),
    INDEX idx_dest_active_region (is_active, region_group),
    INDEX idx_dest_tradition (temple_tradition),
    CONSTRAINT chk_active_serial_no
        CHECK (is_active = 0 OR (serial_no IS NOT NULL AND serial_no >= 1))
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


-- Table 4: users (Registered Traveller Accounts; Admin remains environment-configured & separate)
CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT,
    display_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL,
    pending_email VARCHAR(255) NULL,
    password_hash VARCHAR(255) NULL,
    email_verified TINYINT(1) NOT NULL DEFAULT 0,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    terms_accepted_at TIMESTAMP NULL,
    avatar_url VARCHAR(500) NULL,
    session_version INT NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    last_login_at TIMESTAMP NULL,
    PRIMARY KEY (user_id),
    CONSTRAINT uq_users_email
        UNIQUE (email),
    INDEX idx_users_active_verified (is_active, email_verified),
    CONSTRAINT chk_users_session_version
        CHECK (session_version >= 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- Table 5: oauth_accounts (External Identity Provider Links; Zero Permanent Access Tokens)
CREATE TABLE IF NOT EXISTS oauth_accounts (
    oauth_id INT AUTO_INCREMENT,
    user_id INT NOT NULL,
    provider ENUM('google', 'github') NOT NULL,
    provider_user_id VARCHAR(255) NOT NULL,
    provider_email VARCHAR(255) NULL,
    provider_email_verified TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (oauth_id),
    CONSTRAINT uq_oauth_provider_uid
        UNIQUE (provider, provider_user_id),
    CONSTRAINT uq_oauth_user_provider
        UNIQUE (user_id, provider),
    CONSTRAINT fk_oauth_user
        FOREIGN KEY (user_id)
        REFERENCES users (user_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- Table 6: auth_tokens (Single-Use Hashed Tokens for Verification, Email Change & Password Reset)
CREATE TABLE IF NOT EXISTS auth_tokens (
    token_id INT AUTO_INCREMENT,
    user_id INT NOT NULL,
    token_hash CHAR(64) NOT NULL,
    purpose ENUM('email_verify', 'password_reset', 'email_change') NOT NULL,
    target_email VARCHAR(255) NULL,
    expires_at DATETIME NOT NULL,
    used_at DATETIME NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (token_id),
    CONSTRAINT uq_auth_token_hash
        UNIQUE (token_hash),
    INDEX idx_auth_tokens_user_purpose (user_id, purpose),
    INDEX idx_auth_tokens_expires (expires_at),
    CONSTRAINT fk_auth_tokens_user
        FOREIGN KEY (user_id)
        REFERENCES users (user_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- Table 7: saved_destinations (User Bookmarks / Favourites)
CREATE TABLE IF NOT EXISTS saved_destinations (
    saved_id INT AUTO_INCREMENT,
    user_id INT NOT NULL,
    destination_id INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (saved_id),
    CONSTRAINT uq_saved_user_dest
        UNIQUE (user_id, destination_id),
    INDEX idx_saved_dest (destination_id),
    CONSTRAINT fk_saved_user
        FOREIGN KEY (user_id)
        REFERENCES users (user_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_saved_destination
        FOREIGN KEY (destination_id)
        REFERENCES destination_core (destination_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- Table 8: trip_plans (Owner-Scoped Itineraries; user_id NULL strictly reserved for legacy pre-V3 trips)
CREATE TABLE IF NOT EXISTS trip_plans (
    trip_id INT AUTO_INCREMENT,
    user_id INT NULL,
    trip_name VARCHAR(150) NOT NULL,
    starting_city VARCHAR(100) NOT NULL,
    planned_duration_days INT NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (trip_id),
    INDEX idx_trip_plans_user_updated (user_id, updated_at),
    CONSTRAINT fk_trip_owner
        FOREIGN KEY (user_id)
        REFERENCES users (user_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT chk_trip_duration_range
        CHECK (planned_duration_days >= 1 AND planned_duration_days <= 90)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- Table 9: trip_plan_destinations (Ordered M:N junction table)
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


-- Table 10: rate_limits (Shared Persistent Rate-Limit Buckets; Hashed Keys Only, Zero Raw PII)
CREATE TABLE IF NOT EXISTS rate_limits (
    bucket_key CHAR(64) NOT NULL,
    hit_count INT NOT NULL DEFAULT 1,
    window_started_at DATETIME NOT NULL,
    expires_at DATETIME NOT NULL,
    PRIMARY KEY (bucket_key),
    INDEX idx_rate_limits_expires (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
