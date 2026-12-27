"""
init_db.py - Safe Database Initialization for YatraSetu V3
Creates the configured MySQL database (Config.MYSQL_DATABASE) and all canonical
V3 application tables if they do not exist, and upgrades legacy V2 trip_plans safely.
Never drops databases or tables, and never erases existing records.
"""

import os
import re
import sys
import mysql.connector
from config import Config


EXPECTED_TABLES = {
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
}


def validate_db_identifier(name):
    """Ensures database name is a safe SQL identifier."""
    if not name or not re.match(r'^[A-Za-z0-9_]+$', name):
        raise ValueError(
            f"Invalid MYSQL_DATABASE name '{name}'. Only letters, numbers, and underscores are allowed."
        )
    return name


def parse_schema_statements(schema_sql):
    """
    Splits SQL DDL script into individual statements, ignoring comments and any
    hardcoded CREATE DATABASE / USE directives so Config.MYSQL_DATABASE is always honored.
    """
    statements = []
    current = []
    for line in schema_sql.splitlines():
        clean_line = line.strip()
        if clean_line.startswith('--') or not clean_line:
            continue
        current.append(line)
        if clean_line.endswith(';'):
            stmt = '\n'.join(current).strip()
            current = []
            if not stmt:
                continue
            upper_stmt = stmt.upper().lstrip()
            if upper_stmt.startswith('CREATE DATABASE') or upper_stmt.startswith('USE '):
                continue
            statements.append(stmt)
    return statements


def ensure_check_constraints(cursor, db_name):
    """
    Safely adds missing CHECK constraints on existing installations without dropping
    or modifying tables/data. Skips cleanly if constraints already exist.
    """
    desired_checks = [
        (
            'budget_estimates',
            'chk_budget_durations',
            'CHECK (trip_duration_days >= 1 AND accommodation_nights >= 0 AND accommodation_nights <= trip_duration_days)'
        ),
        (
            'budget_estimates',
            'chk_budget_non_negative',
            'CHECK (long_distance_round_trip_cost_inr >= 0 AND onward_transport_cost_inr >= 0 AND '
            'local_transport_cost_inr >= 0 AND accommodation_cost_inr >= 0 AND '
            'food_and_water_cost_inr >= 0 AND entry_and_mandatory_fees_inr >= 0 AND '
            'other_essential_cost_inr >= 0 AND contingency_cost_inr >= 0 AND '
            'estimated_total_budget_inr >= 0)'
        ),
        (
            'budget_estimates',
            'chk_budget_total_exact_sum',
            'CHECK (estimated_total_budget_inr = ('
            'long_distance_round_trip_cost_inr + onward_transport_cost_inr + '
            'local_transport_cost_inr + accommodation_cost_inr + '
            'food_and_water_cost_inr + entry_and_mandatory_fees_inr + '
            'other_essential_cost_inr + contingency_cost_inr))'
        ),
        (
            'trip_plans',
            'chk_trip_duration_range',
            'CHECK (planned_duration_days >= 1 AND planned_duration_days <= 90)'
        ),
        (
            'trip_plan_destinations',
            'chk_stop_days_range',
            'CHECK (planned_days >= 1 AND planned_days <= 30)'
        ),
        (
            'users',
            'chk_users_session_version',
            'CHECK (session_version >= 1)'
        ),
        (
            'destination_core',
            'chk_active_serial_no',
            'CHECK (is_active = 0 OR (serial_no IS NOT NULL AND serial_no >= 1))'
        ),
    ]

    cursor.execute("""
        SELECT CONSTRAINT_NAME
        FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = %s AND CONSTRAINT_TYPE = 'CHECK'
    """, (db_name,))
    existing_checks = {row[0] for row in cursor.fetchall()}

    cursor.execute("""
        SELECT TABLE_NAME FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = %s
    """, (db_name,))
    existing_tables = {row[0] for row in cursor.fetchall()}

    for table_name, constraint_name, check_expr in desired_checks:
        if table_name not in existing_tables:
            continue
        if constraint_name == 'chk_active_serial_no':
            cursor.execute("""
                SELECT COUNT(*) FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'destination_core' AND COLUMN_NAME = 'serial_no'
            """, (db_name,))
            if cursor.fetchone()[0] == 0:
                print("[*] Deferring chk_active_serial_no until migrate_db.py adds destination_core.serial_no.")
                continue
        if constraint_name not in existing_checks:
            cursor.execute(
                f"ALTER TABLE `{table_name}` ADD CONSTRAINT `{constraint_name}` {check_expr};"
            )
            print(f"[OK] Added CHECK constraint '{constraint_name}' on '{table_name}'.")


def ensure_trip_owner_column(cursor, db_name):
    """Upgrades an existing V2 trip_plans table non-destructively with nullable user_id."""
    cursor.execute("""
        SELECT COUNT(*) FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'trip_plans' AND COLUMN_NAME = 'user_id'
    """, (db_name,))
    if cursor.fetchone()[0] == 0:
        cursor.execute("ALTER TABLE `trip_plans` ADD COLUMN `user_id` INT NULL AFTER `trip_id`;")
        print("[OK] Added nullable column trip_plans.user_id.")

    cursor.execute("""
        SELECT COUNT(*) FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'trip_plans' AND INDEX_NAME = 'idx_trip_plans_user_updated'
    """, (db_name,))
    if cursor.fetchone()[0] == 0:
        cursor.execute("ALTER TABLE `trip_plans` ADD INDEX `idx_trip_plans_user_updated` (`user_id`, `updated_at`);")
        print("[OK] Added index idx_trip_plans_user_updated.")

    cursor.execute("""
        SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = %s AND TABLE_NAME = 'trip_plans'
          AND CONSTRAINT_NAME = 'fk_trip_owner' AND CONSTRAINT_TYPE = 'FOREIGN KEY'
    """, (db_name,))
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            ALTER TABLE `trip_plans`
            ADD CONSTRAINT `fk_trip_owner`
            FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
            ON DELETE CASCADE ON UPDATE CASCADE;
        """)
        print("[OK] Added foreign key fk_trip_owner.")


def init_database():
    """Initializes the configured MySQL database and all V3 tables safely."""
    db_name = validate_db_identifier(Config.MYSQL_DATABASE)

    print("=" * 60)
    print("YatraSetu V3: Safe Database Initialization")
    print(f"Target Server: {Config.MYSQL_HOST}:{Config.MYSQL_PORT}")
    print(f"Database:      {db_name}")
    print(f"User:          {Config.MYSQL_USER}")
    print("=" * 60)

    try:
        conn = mysql.connector.connect(**Config.get_db_config(include_database=False, use_admin=True))
        cursor = conn.cursor()
        print("[OK] Connected to MySQL Server successfully.")
    except mysql.connector.Error as err:
        print(f"[ERROR] Error connecting to MySQL Server ({err.errno}): {err.msg}")
        print("\nTroubleshooting tips:")
        print("1. Ensure MySQL Server is running locally (e.g., in Services or via command line).")
        print("2. Check credentials in .env file (copy from .env.example).")
        print("3. Verify MYSQL_PORT (default 3306) and MYSQL_USER/PASSWORD.")
        return False

    try:
        print(f"[*] Ensuring database '{db_name}' exists...")
        cursor.execute(f"""
            CREATE DATABASE IF NOT EXISTS `{db_name}`
            CHARACTER SET utf8mb4
            COLLATE utf8mb4_unicode_ci;
        """)
        cursor.execute(f"USE `{db_name}`;")
        print(f"[OK] Database '{db_name}' is active.")

        schema_path = os.path.join(os.path.dirname(__file__), 'sql', 'schema.sql')
        if not os.path.exists(schema_path):
            print(f"[ERROR] Schema file not found at: {schema_path}")
            return False

        with open(schema_path, 'r', encoding='utf-8') as f:
            schema_sql = f.read()

        statements = parse_schema_statements(schema_sql)
        print(f"[*] Executing {len(statements)} schema statements...")
        for stmt in statements:
            cursor.execute(stmt)

        ensure_trip_owner_column(cursor, db_name)
        ensure_check_constraints(cursor, db_name)
        conn.commit()

        cursor.execute("SHOW TABLES;")
        tables = [row[0] for row in cursor.fetchall()]

        print("\nExisting Tables in database:")
        for t in tables:
            marker = "[OK]" if t in EXPECTED_TABLES else "[?]"
            print(f"  {marker} {t}")

        missing = EXPECTED_TABLES - set(tables)
        if missing:
            print(f"[WARN] Missing tables: {missing}")
            return False

        print(f"\n[OK] All {len(EXPECTED_TABLES)} required YatraSetu V3 tables verified successfully!")
        return True

    except mysql.connector.Error as err:
        conn.rollback()
        print(f"[ERROR] Database execution error ({err.errno}): {err.msg}")
        return False
    finally:
        cursor.close()
        conn.close()


if __name__ == '__main__':
    success = init_database()
    sys.exit(0 if success else 1)
