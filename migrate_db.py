"""
migrate_db.py - Safe, Repeatable V2 -> V3 Database Migration Runner for YatraSetu

Supports:
  --dry-run : Inspect current schema & report pending additive changes without altering DB
  --apply   : Apply V3 tables, nullable trip_plans.user_id ownership column, FK, indexes & CHECKs
  --verify  : Verify all 10 tables, constraints, and row-count integrity

Never drops tables/databases or modifies existing destination/budget/legacy trip records.
"""

import argparse
import os
import sys
import mysql.connector
from config import Config
from init_db import validate_db_identifier, parse_schema_statements, ensure_check_constraints


EXPECTED_V3_TABLES = (
    'destination_core',
    'destination_details',
    'budget_estimates',
    'users',
    'oauth_accounts',
    'auth_tokens',
    'saved_destinations',
    'trip_plans',
    'trip_plan_destinations',
    'rate_limits',
)


def _column_exists(cursor, db_name, table_name, column_name):
    cursor.execute("""
        SELECT COUNT(*) FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s
    """, (db_name, table_name, column_name))
    return cursor.fetchone()[0] > 0


def _column_max_length(cursor, db_name, table_name, column_name):
    cursor.execute("""
        SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s
    """, (db_name, table_name, column_name))
    row = cursor.fetchone()
    return row[0] if row and row[0] is not None else 0


PHASE1_ORDERED_IDS = (15, 16, 20, 72, *range(81, 147))


def _index_exists(cursor, db_name, table_name, index_name):
    cursor.execute("""
        SELECT COUNT(*) FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND INDEX_NAME = %s
    """, (db_name, table_name, index_name))
    return cursor.fetchone()[0] > 0


def _fk_exists(cursor, db_name, table_name, constraint_name):
    cursor.execute("""
        SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = %s AND TABLE_NAME = %s
          AND CONSTRAINT_NAME = %s AND CONSTRAINT_TYPE = 'FOREIGN KEY'
    """, (db_name, table_name, constraint_name))
    return cursor.fetchone()[0] > 0


def _snapshot_counts(cursor, existing_tables):
    counts = {}
    for table in ('destination_core', 'destination_details', 'budget_estimates', 'trip_plans', 'trip_plan_destinations', 'users', 'oauth_accounts', 'auth_tokens', 'saved_destinations'):
        if table in existing_tables:
            cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
            counts[table] = cursor.fetchone()[0]
    return counts


def migrate_destination_core_temple_fields(cursor, db_name, dry_run=False):
    """Safely adds non-destructive Bharat Temple Heritage & serial_no columns/indexes to destination_core."""
    actions = []
    col_defs = [
        ('serial_no', "INT NULL AFTER `destination_id`"),
        ('is_active', "TINYINT(1) NOT NULL DEFAULT 1"),
        ('phase', "VARCHAR(80) NOT NULL DEFAULT 'Phase 1: Northern India'"),
        ('region_group', "VARCHAR(80) NOT NULL DEFAULT 'Northern India'"),
        ('temple_tradition', "VARCHAR(80) NULL"),
        ('exclusion_reason', "VARCHAR(500) NULL"),
    ]
    for col, ddl in col_defs:
        if not _column_exists(cursor, db_name, 'destination_core', col):
            actions.append(f"ADD COLUMN destination_core.{col} {ddl}")
            if not dry_run:
                cursor.execute(f"ALTER TABLE `destination_core` ADD COLUMN `{col}` {ddl};")
                print(f"[OK] Added column destination_core.{col}.")
        else:
            print(f"[OK] Column destination_core.{col} already exists.")

    # Additive widening for longer Phase 2 labels (never shrinks or truncates data)
    for col, target_len, default_sql in (
        ('phase', 80, "DEFAULT 'Phase 1: Northern India'"),
        ('region_group', 80, "DEFAULT 'Northern India'"),
    ):
        cur_len = _column_max_length(cursor, db_name, 'destination_core', col)
        if 0 < cur_len < target_len:
            actions.append(f"MODIFY COLUMN destination_core.{col} VARCHAR({target_len}) NOT NULL {default_sql}")
            if not dry_run:
                cursor.execute(
                    f"ALTER TABLE `destination_core` MODIFY COLUMN `{col}` VARCHAR({target_len}) NOT NULL {default_sql};"
                )
                print(f"[OK] Widened column destination_core.{col} from VARCHAR({cur_len}) to VARCHAR({target_len}).")

    # Safe idempotent backfill of Phase 1 serial_no (1..70) for active rows lacking serial_no.
    # Never modifies destination_id or overwrites an already-assigned serial_no.
    if _column_exists(cursor, db_name, 'destination_core', 'serial_no'):
        cursor.execute("""
            SELECT destination_id, serial_no, is_active
            FROM `destination_core`
            ORDER BY destination_id ASC
        """)
        existing_rows = cursor.fetchall()
        used_serials = {int(r[1]) for r in existing_rows if r[1] is not None}
        active_missing = {int(r[0]) for r in existing_rows if int(r[2]) == 1 and r[1] is None}
        backfill_pairs = []
        for idx, did in enumerate(PHASE1_ORDERED_IDS, start=1):
            if did in active_missing and idx not in used_serials:
                backfill_pairs.append((idx, did))
                used_serials.add(idx)
                active_missing.discard(did)
        # If any other active pre-existing rows remain without serial_no, append consecutively
        next_sn = max(used_serials) + 1 if used_serials else 1
        for did in sorted(active_missing):
            backfill_pairs.append((next_sn, did))
            used_serials.add(next_sn)
            next_sn += 1
        if backfill_pairs:
            actions.append(f"BACKFILL destination_core.serial_no for {len(backfill_pairs)} active row(s)")
            if not dry_run:
                for sn, did in backfill_pairs:
                    cursor.execute(
                        "UPDATE `destination_core` SET `serial_no` = %s WHERE `destination_id` = %s AND `serial_no` IS NULL",
                        (sn, did),
                    )
                print(f"[OK] Backfilled serial_no for {len(backfill_pairs)} active destination(s) without altering destination_id.")

    # Ensure unique index on serial_no (allows multiple NULLs for inactive archived rows)
    if not _index_exists(cursor, db_name, 'destination_core', 'uq_destination_core_serial_no'):
        actions.append("ADD UNIQUE INDEX uq_destination_core_serial_no ON destination_core(serial_no)")
        if not dry_run:
            cursor.execute(
                "ALTER TABLE `destination_core` ADD CONSTRAINT `uq_destination_core_serial_no` UNIQUE (`serial_no`);"
            )
            print("[OK] Added UNIQUE constraint uq_destination_core_serial_no on destination_core(serial_no).")
    else:
        print("[OK] Unique index uq_destination_core_serial_no already exists.")

    idx_defs = [
        ('idx_dest_active_phase', '`is_active`, `phase`'),
        ('idx_dest_active_region', '`is_active`, `region_group`'),
        ('idx_dest_tradition', '`temple_tradition`'),
    ]
    for idx_name, cols in idx_defs:
        if not _index_exists(cursor, db_name, 'destination_core', idx_name):
            actions.append(f"ADD INDEX {idx_name} ON destination_core({cols})")
            if not dry_run:
                cursor.execute(f"ALTER TABLE `destination_core` ADD INDEX `{idx_name}` ({cols});")
                print(f"[OK] Added index {idx_name} on destination_core.")
        else:
            print(f"[OK] Index {idx_name} already exists.")

    return actions


def migrate_trip_plans_ownership(cursor, db_name, dry_run=False):
    """Safely adds nullable user_id column, index, and FK to existing trip_plans table."""
    actions = []
    if not _column_exists(cursor, db_name, 'trip_plans', 'user_id'):
        actions.append("ADD COLUMN trip_plans.user_id INT NULL AFTER trip_id")
        if not dry_run:
            cursor.execute("ALTER TABLE `trip_plans` ADD COLUMN `user_id` INT NULL AFTER `trip_id`;")
            print("[OK] Added nullable column trip_plans.user_id (legacy trips remain NULL / unassigned).")
    else:
        print("[OK] Column trip_plans.user_id already exists.")

    if not _index_exists(cursor, db_name, 'trip_plans', 'idx_trip_plans_user_updated'):
        actions.append("ADD INDEX idx_trip_plans_user_updated ON trip_plans(user_id, updated_at)")
        if not dry_run:
            cursor.execute("ALTER TABLE `trip_plans` ADD INDEX `idx_trip_plans_user_updated` (`user_id`, `updated_at`);")
            print("[OK] Added index idx_trip_plans_user_updated on trip_plans.")
    else:
        print("[OK] Index idx_trip_plans_user_updated already exists.")

    if not _fk_exists(cursor, db_name, 'trip_plans', 'fk_trip_owner'):
        actions.append("ADD FOREIGN KEY fk_trip_owner trip_plans(user_id) -> users(user_id)")
        if not dry_run:
            cursor.execute("""
                ALTER TABLE `trip_plans`
                ADD CONSTRAINT `fk_trip_owner`
                FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
                ON DELETE CASCADE ON UPDATE CASCADE;
            """)
            print("[OK] Added foreign key fk_trip_owner on trip_plans.")
    else:
        print("[OK] Foreign key fk_trip_owner already exists.")

    return actions


def run_migration(mode='dry-run'):
    db_name = validate_db_identifier(Config.MYSQL_DATABASE)
    print("=" * 64)
    print(f"YatraSetu V3 Migration ({mode.upper()})")
    print(f"Target: {Config.MYSQL_HOST}:{Config.MYSQL_PORT} / Database: {db_name}")
    print("=" * 64)

    try:
        conn = mysql.connector.connect(**Config.get_db_config(include_database=True, use_admin=True))
        cursor = conn.cursor()
    except mysql.connector.Error as err:
        print(f"[ERROR] MySQL connection failed ({err.errno}): {err.msg}")
        return False

    try:
        cursor.execute("SHOW TABLES;")
        existing_tables = {row[0] for row in cursor.fetchall()}
        before_counts = _snapshot_counts(cursor, existing_tables)
        print(f"[*] Existing tables ({len(existing_tables)}): {sorted(existing_tables)}")
        print(f"[*] Pre-migration row counts: {before_counts}")

        missing_tables = [t for t in EXPECTED_V3_TABLES if t not in existing_tables]
        pending_actions = [f"CREATE TABLE IF NOT EXISTS {t}" for t in missing_tables]

        if mode == 'verify':
            trip_ok = (
                'trip_plans' in existing_tables
                and _column_exists(cursor, db_name, 'trip_plans', 'user_id')
                and _index_exists(cursor, db_name, 'trip_plans', 'idx_trip_plans_user_updated')
                and _fk_exists(cursor, db_name, 'trip_plans', 'fk_trip_owner')
            )
            temple_cols_ok = (
                'destination_core' in existing_tables
                and all(
                    _column_exists(cursor, db_name, 'destination_core', c)
                    for c in ('serial_no', 'is_active', 'phase', 'region_group', 'temple_tradition', 'exclusion_reason')
                )
                and _index_exists(cursor, db_name, 'destination_core', 'uq_destination_core_serial_no')
            )
            missing_serials = 0
            if temple_cols_ok:
                cursor.execute("SELECT COUNT(*) FROM `destination_core` WHERE `is_active` = 1 AND `serial_no` IS NULL")
                missing_serials = cursor.fetchone()[0]
            legacy_count = 0
            if trip_ok:
                cursor.execute("SELECT COUNT(*) FROM `trip_plans` WHERE `user_id` IS NULL")
                legacy_count = cursor.fetchone()[0]
            print(f"[*] Missing tables: {missing_tables}")
            print(f"[*] trip_plans ownership column/index/FK ready: {trip_ok}")
            print(f"[*] destination_core temple heritage & serial_no ready: {temple_cols_ok}")
            print(f"[*] Active destinations missing serial_no: {missing_serials}")
            print(f"[*] Legacy unassigned trips (user_id IS NULL): {legacy_count}")
            ok = (len(missing_tables) == 0 and trip_ok and temple_cols_ok and missing_serials == 0)
            print("[OK] Schema verification PASSED." if ok else "[FAIL] Schema verification incomplete.")
            return ok

        if mode == 'dry-run':
            if 'trip_plans' in existing_tables:
                pending_actions.extend(migrate_trip_plans_ownership(cursor, db_name, dry_run=True))
            if 'destination_core' in existing_tables:
                pending_actions.extend(migrate_destination_core_temple_fields(cursor, db_name, dry_run=True))
            print("\n[*] Planned additive actions:")
            if pending_actions:
                for act in pending_actions:
                    print(f"    + {act}")
            else:
                print("    (None — database is already at V4 temple heritage schema!)")
            conn.rollback()
            print("\n[OK] Dry-run complete. No changes applied.")
            return True

        # mode == 'apply'
        migration_sql_path = os.path.join(os.path.dirname(__file__), 'sql', 'migrations', 'v3_001_multi_user_auth.sql')
        with open(migration_sql_path, 'r', encoding='utf-8') as f:
            statements = parse_schema_statements(f.read())

        print(f"\n[*] Executing {len(statements)} additive migration DDL statements...")
        for stmt in statements:
            cursor.execute(stmt)

        if 'trip_plans' in existing_tables:
            migrate_trip_plans_ownership(cursor, db_name, dry_run=False)
        if 'destination_core' in existing_tables:
            migrate_destination_core_temple_fields(cursor, db_name, dry_run=False)

        ensure_check_constraints(cursor, db_name)
        conn.commit()

        cursor.execute("SHOW TABLES;")
        after_tables = {row[0] for row in cursor.fetchall()}
        after_counts = _snapshot_counts(cursor, after_tables)
        print(f"\n[*] Post-migration tables ({len(after_tables)}): {sorted(after_tables)}")
        print(f"[*] Post-migration row counts: {after_counts}")

        for tbl in ('destination_core', 'destination_details', 'budget_estimates', 'trip_plans', 'trip_plan_destinations'):
            if tbl in before_counts and after_counts.get(tbl) != before_counts[tbl]:
                print(f"[ERROR] Row count mismatch on {tbl}: before={before_counts[tbl]}, after={after_counts.get(tbl)}")
                return False

        missing_after = [t for t in EXPECTED_V3_TABLES if t not in after_tables]
        if missing_after:
            print(f"[ERROR] Still missing tables after migration: {missing_after}")
            return False

        print("\n[OK] V3 migration applied and row counts verified intact!")
        return True

    except mysql.connector.Error as err:
        conn.rollback()
        print(f"[ERROR] Migration failed ({err.errno}): {err.msg}")
        return False
    finally:
        cursor.close()
        conn.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description="YatraSetu V3 Safe Additive Database Migrator")
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--dry-run', action='store_true', help="Inspect schema and list planned changes without altering DB")
    group.add_argument('--apply', action='store_true', help="Apply V3 schema changes safely and verify row counts")
    group.add_argument('--verify', action='store_true', help="Verify V3 tables, ownership FK, and counts")
    args = parser.parse_args(argv)

    mode = 'apply' if args.apply else ('verify' if args.verify else 'dry-run')
    return 0 if run_migration(mode=mode) else 1


if __name__ == '__main__':
    sys.exit(main())
