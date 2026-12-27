-- ============================================================================
-- Migration: v4_001_temple_heritage.sql
-- Purpose:   Non-destructively evolve destination_core for the Bharat Temple
--            Heritage Platform (phase metadata, region_group, temple_tradition,
--            soft-deactivation flag is_active, and auditable exclusion_reason).
-- Safety:    No DROP DATABASE, DROP TABLE, or TRUNCATE.
--            Excluded non-temple destinations are soft-deactivated (is_active=0)
--            so existing foreign keys (saved_destinations, trip_plan_destinations)
--            and user-associated records are NEVER destroyed.
-- Note:      Apply idempotently via `python migrate_db.py --apply`.
-- ============================================================================

-- Additive columns (applied conditionally by migrate_db.py if absent):
--   ALTER TABLE destination_core ADD COLUMN is_active TINYINT(1) NOT NULL DEFAULT 1;
--   ALTER TABLE destination_core ADD COLUMN phase VARCHAR(50) NOT NULL DEFAULT 'Phase 1: Northern India';
--   ALTER TABLE destination_core ADD COLUMN region_group VARCHAR(60) NOT NULL DEFAULT 'Northern India';
--   ALTER TABLE destination_core ADD COLUMN temple_tradition VARCHAR(80) NULL;
--   ALTER TABLE destination_core ADD COLUMN exclusion_reason VARCHAR(500) NULL;
--   ALTER TABLE destination_core ADD INDEX idx_dest_active_phase (is_active, phase);
--   ALTER TABLE destination_core ADD INDEX idx_dest_active_region (is_active, region_group);
--   ALTER TABLE destination_core ADD INDEX idx_dest_tradition (temple_tradition);

SELECT 1;
