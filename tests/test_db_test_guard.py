"""
tests/test_db_test_guard.py - Unit tests proving fail-closed test DB isolation.
"""

import os
import unittest
from unittest.mock import MagicMock, patch

from config import Config
from tests.db_test_guard import (
    require_isolated_test_db,
    validate_test_app_env,
    validate_test_db_name,
)


class TestDatabaseIsolationGuard(unittest.TestCase):

    def test_rejects_protected_and_non_test_database_names(self):
        forbidden = [
            'yatrasetu_db',
            'YatraSetu_DB',
            'yatrasetu',
            'mysql',
            'information_schema',
            'performance_schema',
            'sys',
            'production',
            'yatrasetu_prod',
            'other_app_test',
            'sandbox_ci',
            'yatrasetu_test; DROP TABLE users',
            '',
            '   ',
            None,
        ]
        for bad in forbidden:
            with self.subTest(db_name=bad):
                with self.assertRaises(RuntimeError):
                    validate_test_db_name(bad)

    def test_accepts_dedicated_test_and_ci_database_names(self):
        for good in ('yatrasetu_test', 'yatrasetu_ci', 'yatrasetu_test_local', 'YatraSetu_Test'):
            with self.subTest(db_name=good):
                self.assertEqual(validate_test_db_name(good), good)

    def test_requires_app_env_testing(self):
        for bad_env in ('development', 'production', '', 'staging'):
            with self.subTest(app_env=bad_env):
                with patch.object(Config, 'APP_ENV', bad_env), \
                     patch.dict(os.environ, {'APP_ENV': bad_env}, clear=False):
                    with self.assertRaises(RuntimeError):
                        validate_test_app_env()

        with patch.object(Config, 'APP_ENV', 'testing'), \
             patch.dict(os.environ, {'APP_ENV': 'production'}, clear=False):
            with self.assertRaises(RuntimeError):
                validate_test_app_env()

    def test_refuses_yatrasetu_db_without_opening_any_connection(self):
        fake_db = MagicMock()
        with patch.object(Config, 'APP_ENV', 'testing'), \
             patch.object(Config, 'MYSQL_DATABASE', 'yatrasetu_db'), \
             patch.dict(os.environ, {'APP_ENV': 'testing', 'MYSQL_DATABASE': 'yatrasetu_db'}, clear=False):
            with self.assertRaises(RuntimeError) as ctx:
                require_isolated_test_db(fake_db)
        self.assertIn('yatrasetu_db', str(ctx.exception))
        fake_db.check_db_connection.assert_not_called()
        fake_db.get_db_connection.assert_not_called()

    def test_refuses_non_testing_app_env_without_opening_connection(self):
        fake_db = MagicMock()
        with patch.object(Config, 'APP_ENV', 'development'), \
             patch.object(Config, 'MYSQL_DATABASE', 'yatrasetu_test'), \
             patch.dict(os.environ, {'APP_ENV': 'development', 'MYSQL_DATABASE': 'yatrasetu_test'}, clear=False):
            with self.assertRaises(RuntimeError) as ctx:
                require_isolated_test_db(fake_db)
        self.assertIn('APP_ENV', str(ctx.exception))
        fake_db.check_db_connection.assert_not_called()

    def test_refuses_mismatch_between_env_and_config(self):
        fake_db = MagicMock()
        with patch.object(Config, 'APP_ENV', 'testing'), \
             patch.object(Config, 'MYSQL_DATABASE', 'yatrasetu_test'), \
             patch.dict(os.environ, {'APP_ENV': 'testing', 'MYSQL_DATABASE': 'yatrasetu_ci'}, clear=False):
            with self.assertRaises(RuntimeError) as ctx:
                require_isolated_test_db(fake_db)
        self.assertIn('does not match', str(ctx.exception))
        fake_db.check_db_connection.assert_not_called()

    def test_refuses_when_server_reports_protected_active_database(self):
        fake_cur = MagicMock()
        fake_cur.fetchone.return_value = ('yatrasetu_db',)
        fake_conn = MagicMock()
        fake_conn.cursor.return_value = fake_cur

        fake_db = MagicMock()
        fake_db.check_db_connection.return_value = (True, 'ok')
        fake_db.get_db_connection.return_value = fake_conn

        with patch.object(Config, 'APP_ENV', 'testing'), \
             patch.object(Config, 'MYSQL_DATABASE', 'yatrasetu_test'), \
             patch.dict(os.environ, {'APP_ENV': 'testing', 'MYSQL_DATABASE': 'yatrasetu_test'}, clear=False):
            with self.assertRaises(RuntimeError) as ctx:
                require_isolated_test_db(fake_db)
        self.assertIn('SELECT DATABASE()', str(ctx.exception))
        fake_conn.close.assert_called_once()

    def test_accepts_verified_isolated_test_database(self):
        fake_cur = MagicMock()
        fake_cur.fetchone.return_value = ('yatrasetu_test',)
        fake_conn = MagicMock()
        fake_conn.cursor.return_value = fake_cur

        fake_db = MagicMock()
        fake_db.check_db_connection.return_value = (True, 'ok')
        fake_db.get_db_connection.return_value = fake_conn

        with patch.object(Config, 'APP_ENV', 'testing'), \
             patch.object(Config, 'MYSQL_DATABASE', 'yatrasetu_test'), \
             patch.dict(os.environ, {'APP_ENV': 'testing', 'MYSQL_DATABASE': 'yatrasetu_test'}, clear=False):
            ok, db_name = require_isolated_test_db(fake_db)
        self.assertTrue(ok)
        self.assertEqual(db_name, 'yatrasetu_test')
        fake_conn.close.assert_called_once()

    def test_returns_false_when_isolated_test_db_offline_without_fallback(self):
        fake_db = MagicMock()
        fake_db.check_db_connection.return_value = (False, "Database 'yatrasetu_test' does not exist yet.")
        with patch.object(Config, 'APP_ENV', 'testing'), \
             patch.object(Config, 'MYSQL_DATABASE', 'yatrasetu_test'), \
             patch.dict(os.environ, {'APP_ENV': 'testing', 'MYSQL_DATABASE': 'yatrasetu_test'}, clear=False):
            ok, msg = require_isolated_test_db(fake_db)
        self.assertFalse(ok)
        self.assertIn('yatrasetu_test', msg)
        fake_db.get_db_connection.assert_not_called()


if __name__ == '__main__':
    unittest.main()
