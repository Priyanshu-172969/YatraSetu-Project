"""
db.py - Database Connection and Query Management for YatraSetu
Handles MySQL connections using official mysql-connector-python,
ensuring parameterized queries, transaction safety, and clean resource cleanup.
"""

import logging
import os
import threading
import time
import mysql.connector
from mysql.connector import Error as MySQLError
from mysql.connector import PoolError, pooling
from contextlib import contextmanager
from config import Config

logger = logging.getLogger(__name__)

_POOL_LOCK = threading.Lock()
_POOL = None
_POOL_KEY = None


def _pool_size():
    try:
        size = int(os.getenv('MYSQL_POOL_SIZE', '8'))
    except (ValueError, TypeError):
        size = 8
    return max(1, min(size, 32))


def _pool_wait_timeout():
    try:
        timeout = float(os.getenv('MYSQL_POOL_WAIT_TIMEOUT', '5.0'))
    except (ValueError, TypeError):
        timeout = 5.0
    return max(0.0, min(timeout, 30.0))


def reset_connection_pool():
    """Drops the cached connection pool reference (used on config changes or teardown)."""
    global _POOL, _POOL_KEY
    with _POOL_LOCK:
        _POOL = None
        _POOL_KEY = None


def _get_or_create_pool(config):
    global _POOL, _POOL_KEY
    key = (
        config.get('host'),
        config.get('port'),
        config.get('database'),
        config.get('user'),
    )
    with _POOL_LOCK:
        if _POOL is not None and _POOL_KEY == key:
            return _POOL
        _POOL = pooling.MySQLConnectionPool(
            pool_name='yatrasetu_pool',
            pool_size=_pool_size(),
            pool_reset_session=True,
            **config,
        )
        _POOL_KEY = key
        return _POOL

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


def escape_like(value):
    """Escapes MySQL LIKE wildcard characters (\\, %, _) so user input matches literally."""
    s = str(value or '')
    return s.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')


def get_db_connection(include_database=True):
    """
    Returns a MySQL connection — pooled when targeting the application database,
    or direct when include_database=False (bootstrap / connectivity probes).
    Raises DatabaseConnectionError if connection fails.
    """
    config = Config.get_db_config(include_database=include_database)
    try:
        if include_database:
            pool = _get_or_create_pool(config)
            deadline = time.monotonic() + _pool_wait_timeout()
            delay = 0.01
            while True:
                try:
                    return pool.get_connection()
                except PoolError as err:
                    if 'pool exhausted' not in str(err).lower():
                        raise
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise
                    time.sleep(min(delay, remaining))
                    delay = min(delay * 1.5, 0.05)
        return mysql.connector.connect(**config)
    except (MySQLError, PoolError) as err:
        # Log technical diagnostics server-side; never expose credentials or raw driver details to visitors
        errno = getattr(err, 'errno', 'pool')
        logger.error("MySQL connection failed (%s:%s) errno=%s", Config.MYSQL_HOST, Config.MYSQL_PORT, errno)
        error_msg = f"Unable to connect to MySQL at {Config.MYSQL_HOST}:{Config.MYSQL_PORT}. Error code {errno}."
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
