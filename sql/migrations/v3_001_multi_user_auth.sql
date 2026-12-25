-- ============================================================================
-- Migration: v3_001_multi_user_auth.sql
-- Purpose:   Non-destructively upgrade YatraSetu V2 (5 tables) -> V3 (10 tables)
-- Safety:    No DROP DATABASE, DROP TABLE, or TRUNCATE.
--            All 50 destination_core, 50 destination_details, 150 budget_estimates,
--            and historical trip_plans rows are preserved intact.
--            Existing trip_plans rows receive user_id = NULL (legacy unassigned),
--            accessible strictly through the protected Admin Legacy Trips screen.
-- Note:      Run via `python migrate_db.py --apply` for idempotent conditional
--            execution of the ALTER TABLE statements on MySQL 8.0+.
-- ============================================================================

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
    CONSTRAINT uq_users_email UNIQUE (email),
    INDEX idx_users_active_verified (is_active, email_verified),
    CONSTRAINT chk_users_session_version CHECK (session_version >= 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    CONSTRAINT uq_oauth_provider_uid UNIQUE (provider, provider_user_id),
    CONSTRAINT uq_oauth_user_provider UNIQUE (user_id, provider),
    CONSTRAINT fk_oauth_user FOREIGN KEY (user_id) REFERENCES users (user_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    CONSTRAINT uq_auth_token_hash UNIQUE (token_hash),
    INDEX idx_auth_tokens_user_purpose (user_id, purpose),
    INDEX idx_auth_tokens_expires (expires_at),
    CONSTRAINT fk_auth_tokens_user FOREIGN KEY (user_id) REFERENCES users (user_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS saved_destinations (
    saved_id INT AUTO_INCREMENT,
    user_id INT NOT NULL,
    destination_id INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (saved_id),
    CONSTRAINT uq_saved_user_dest UNIQUE (user_id, destination_id),
    INDEX idx_saved_dest (destination_id),
    CONSTRAINT fk_saved_user FOREIGN KEY (user_id) REFERENCES users (user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_saved_destination FOREIGN KEY (destination_id) REFERENCES destination_core (destination_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rate_limits (
    bucket_key CHAR(64) NOT NULL,
    hit_count INT NOT NULL DEFAULT 1,
    window_started_at DATETIME NOT NULL,
    expires_at DATETIME NOT NULL,
    PRIMARY KEY (bucket_key),
    INDEX idx_rate_limits_expires (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Conditional ALTER steps (applied safely by migrate_db.py when absent):
-- ALTER TABLE trip_plans ADD COLUMN user_id INT NULL AFTER trip_id;
-- ALTER TABLE trip_plans ADD INDEX idx_trip_plans_user_updated (user_id, updated_at);
-- ALTER TABLE trip_plans ADD CONSTRAINT fk_trip_owner FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE ON UPDATE CASCADE;
