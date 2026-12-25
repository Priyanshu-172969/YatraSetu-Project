"""
db.py - Database Connection and Query Management for YatraSetu
Handles MySQL connections using official mysql-connector-python,
ensuring parameterized queries, transaction safety, and clean resource cleanup.
"""

import logging
import mysql.connector
from mysql.connector import Error as MySQLError
from contextlib import contextmanager
from config import Config

logger = logging.getLogger(__name__)

PUBLIC_DB_ERROR_MESSAGE = (
    "The service is temporarily unable to reach the database. "
    "Please wait a moment and try again."
)


class DatabaseConnectionError(Exception):
    """Raised when connecting to MySQL server fails."""
    pass


class DatabaseQueryError(Exception):
    """Raised when an executed query fails or violates constraints."""
    pass


def get_db_connection(include_database=True):
    """
    Creates and returns a raw connection to the MySQL server.
    Raises DatabaseConnectionError if connection fails.
    """
    config = Config.get_db_config(include_database=include_database)
    try:
        connection = mysql.connector.connect(**config)
        return connection
    except MySQLError as err:
        # Log technical diagnostics server-side; never expose credentials or raw driver details to visitors
        logger.error("MySQL connection failed (%s:%s) errno=%s", Config.MYSQL_HOST, Config.MYSQL_PORT, err.errno)
        error_msg = f"Unable to connect to MySQL at {Config.MYSQL_HOST}:{Config.MYSQL_PORT}. Error code {err.errno}."
        raise DatabaseConnectionError(error_msg) from None


def check_db_connection():
    """
    Tests connectivity to MySQL server and checks if the database exists.
    Guarantees cursor and connection cleanup even on query failures.
    Returns (status: bool, message: str).
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection(include_database=False)
        cursor = conn.cursor()
        cursor.execute("SELECT VERSION();")
        row = cursor.fetchone()
        version = row[0] if row else "unknown"

        # Check if database exists
        cursor.execute("SHOW DATABASES LIKE %s;", (Config.MYSQL_DATABASE,))
        db_exists = cursor.fetchone() is not None

        if db_exists:
            return True, f"Connected to MySQL {version}. Database '{Config.MYSQL_DATABASE}' is ready."
        return False, f"Connected to MySQL {version}, but database '{Config.MYSQL_DATABASE}' does not exist yet."
    except DatabaseConnectionError as e:
        return False, str(e)
    except Exception as e:
        logger.error("Database connection check failed: %s", type(e).__name__)
        return False, f"Connection check failed ({type(e).__name__})."
    finally:
        if cursor is not None:
            try:
                cursor.close()
            except Exception:
                pass
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


@contextmanager
def get_db_cursor(commit=False, dictionary=True):
    """
    Context manager providing a MySQL cursor.
    Safely commits or rolls back transactions and guarantees closing cursor and connection.

    Usage:
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("INSERT INTO ...", (val,))
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection(include_database=True)
        cursor = conn.cursor(dictionary=dictionary)
        yield cursor
        if commit:
            conn.commit()
    except MySQLError as err:
        if conn:
            try:
                conn.rollback()
            except Exception:
                pass
        raise DatabaseQueryError(f"Database error ({err.errno}): {err.msg}") from err
    except Exception:
        if conn:
            try:
                conn.rollback()
            except Exception:
                pass
        raise
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception:
                pass
        if conn:
            try:
                conn.close()
            except Exception:
                pass


def fetch_all(query, params=None):
    """
    Executes a SELECT query and returns all matching rows as dictionaries.
    """
    with get_db_cursor(commit=False, dictionary=True) as cursor:
        cursor.execute(query, params or ())
        return cursor.fetchall()


def fetch_one(query, params=None):
    """
    Executes a SELECT query and returns the first matching row as a dictionary (or None).
    """
    with get_db_cursor(commit=False, dictionary=True) as cursor:
        cursor.execute(query, params or ())
        return cursor.fetchone()


def execute_query(query, params=None, commit=True):
    """
    Executes an INSERT, UPDATE, or DELETE query.
    Returns the lastrowid for INSERTs, or rowcount for UPDATE/DELETE.
    """
    with get_db_cursor(commit=commit, dictionary=True) as cursor:
        cursor.execute(query, params or ())
        if cursor.lastrowid:
            return cursor.lastrowid
        return cursor.rowcount
