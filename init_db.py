"""
init_db.py - Safe Database Initialization for YatraSetu
Creates the configured MySQL database (Config.MYSQL_DATABASE) and the 5 required
application tables if they do not exist.
Never drops databases or tables, and never erases existing records.
"""

import os
import re
import sys
import mysql.connector
from config import Config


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
    ]

    cursor.execute("""
        SELECT CONSTRAINT_NAME
        FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = %s AND CONSTRAINT_TYPE = 'CHECK'
    """, (db_name,))
    existing_checks = {row[0] for row in cursor.fetchall()}

    for table_name, constraint_name, check_expr in desired_checks:
        if constraint_name not in existing_checks:
            cursor.execute(
                f"ALTER TABLE `{table_name}` ADD CONSTRAINT `{constraint_name}` {check_expr};"
            )
            print(f"[OK] Added CHECK constraint '{constraint_name}' on '{table_name}'.")


def init_database():
    """Initializes the configured MySQL database and five tables safely."""
    db_name = validate_db_identifier(Config.MYSQL_DATABASE)

    print("=" * 60)
    print("YatraSetu: Safe Database Initialization")
    print(f"Target Server: {Config.MYSQL_HOST}:{Config.MYSQL_PORT}")
    print(f"Database:      {db_name}")
    print(f"User:          {Config.MYSQL_USER}")
    print("=" * 60)

    try:
        conn = mysql.connector.connect(
            host=Config.MYSQL_HOST,
            port=Config.MYSQL_PORT,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            charset='utf8mb4'
        )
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

        ensure_check_constraints(cursor, db_name)
        conn.commit()

        cursor.execute("SHOW TABLES;")
        tables = [row[0] for row in cursor.fetchall()]
        expected_tables = {
            'destination_core',
            'destination_details',
            'budget_estimates',
            'trip_plans',
            'trip_plan_destinations'
        }

        print("\nExisting Tables in database:")
        for t in tables:
            marker = "[OK]" if t in expected_tables else "[?]"
            print(f"  {marker} {t}")

        missing = expected_tables - set(tables)
        if missing:
            print(f"[WARN] Missing tables: {missing}")
            return False

        print("\n[OK] All 5 required YatraSetu tables verified successfully!")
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
