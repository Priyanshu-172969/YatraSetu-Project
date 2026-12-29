"""
tests/db_test_guard.py - Fail-closed database isolation guard for automated tests.

All tests that query or mutate a live MySQL database must call
`require_isolated_test_db(real_db)` before connecting. Running live tests
against `yatrasetu_db`, outside `APP_ENV=testing`, or with any non-approved
schema raises RuntimeError immediately before opening a connection.
"""

import os
import re

from config import Config

PROTECTED_DATABASES = frozenset({
    'yatrasetu_db',
    'yatrasetu',
    'mysql',
    'information_schema',
    'performance_schema',
    'sys',
})

# Restrict strictly to dedicated YatraSetu test/CI schemas and approved local variants.
_ALLOWED_TEST_DB_RE = re.compile(
    r'^yatrasetu_(?:test|ci)(?:_[a-z0-9_]+)?$'
)


def validate_test_app_env():
    """Requires APP_ENV=testing in both Config and os.environ (when set)."""
    cfg_env = (Config.APP_ENV or '').strip().lower()
    if cfg_env != 'testing':
        raise RuntimeError(
            f"Refusing to run live database test with Config.APP_ENV='{Config.APP_ENV}'. "
            "Set APP_ENV=testing and MYSQL_DATABASE=yatrasetu_test (or yatrasetu_ci)."
        )
    env_app = os.environ.get('APP_ENV')
    if env_app is not None and env_app.strip().lower() != 'testing':
        raise RuntimeError(
            f"Refusing to run live database test with env APP_ENV='{env_app}'. "
            "Set APP_ENV=testing and MYSQL_DATABASE=yatrasetu_test (or yatrasetu_ci)."
        )
    return 'testing'


def validate_test_db_name(db_name, *, source='MYSQL_DATABASE'):
    """
    Validates that `db_name` explicitly identifies an approved isolated
    YatraSetu test/CI database. Raises RuntimeError (fail-closed) otherwise.
    """
    if not isinstance(db_name, str) or not db_name.strip():
        raise RuntimeError(
            f"Refusing to run live database test: {source} is empty. "
            "Set APP_ENV=testing and MYSQL_DATABASE=yatrasetu_test (or yatrasetu_ci)."
        )

    cleaned = db_name.strip()
    lowered = cleaned.lower()

    if lowered in PROTECTED_DATABASES or not _ALLOWED_TEST_DB_RE.fullmatch(lowered):
        raise RuntimeError(
            f"Refusing to run live database test against non-isolated database '{cleaned}' "
            f"(from {source}). Allowed schemas: yatrasetu_test, yatrasetu_ci, "
            "or yatrasetu_test_<variant>."
        )

    return cleaned


def require_isolated_test_db(real_db_module):
    """
    Fail-closed guard executed BEFORE any live-DB test opens a connection:
      1. Requires APP_ENV=testing in Config and os.environ (when set).
      2. Validates Config.MYSQL_DATABASE is an approved YatraSetu test/CI schema.
      3. If MYSQL_DATABASE is present in os.environ, validates it matches Config.
      4. Checks server connectivity; returns (False, reason) ONLY if MySQL is offline
         or the dedicated test schema has not been initialized yet (never falls back
         to yatrasetu_db).
      5. Confirms SELECT DATABASE() on the live connection also passes validation and
         matches Config.MYSQL_DATABASE.
    """
    validate_test_app_env()
    configured_db = validate_test_db_name(Config.MYSQL_DATABASE, source='Config.MYSQL_DATABASE')

    env_db = os.environ.get('MYSQL_DATABASE')
    if env_db is not None:
        validated_env_db = validate_test_db_name(env_db, source='env MYSQL_DATABASE')
        if validated_env_db.lower() != configured_db.lower():
            raise RuntimeError(
                f"Refusing to run live database test: env MYSQL_DATABASE='{validated_env_db}' "
                f"does not match Config.MYSQL_DATABASE='{configured_db}'."
            )

    ok, msg = real_db_module.check_db_connection()
    if not ok:
        return False, msg

    conn = real_db_module.get_db_connection(include_database=True)
    cur = None
    try:
        cur = conn.cursor()
        cur.execute("SELECT DATABASE();")
        row = cur.fetchone()
        active_db = row[0] if row else None
    finally:
        if cur is not None:
            try:
                cur.close()
            except Exception:
                pass
        try:
            conn.close()
        except Exception:
            pass

    validated_active = validate_test_db_name(active_db, source='SELECT DATABASE()')
    if validated_active.lower() != configured_db.lower():
        raise RuntimeError(
            f"Refusing to run live database test: server selected database '{validated_active}', "
            f"expected '{configured_db}'."
        )

    return True, validated_active
