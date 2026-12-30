"""
tests/test_phase_c_performance.py - Regression tests for Phase C performance fixes (C1–C5).
"""

import unittest
from unittest.mock import MagicMock, patch
from app import create_app
import db as db_mod


class TestPhaseCPerformance(unittest.TestCase):

    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.client = self.app.test_client()

    def test_c1_connection_pool_reused_for_app_queries(self):
        db_mod.reset_connection_pool()
        fake_conn = MagicMock()
        fake_pool = MagicMock()
        fake_pool.get_connection.return_value = fake_conn
        with patch('db.pooling.MySQLConnectionPool', return_value=fake_pool) as mock_ctor:
            c1 = db_mod.get_db_connection(include_database=True)
            c2 = db_mod.get_db_connection(include_database=True)
        self.assertIs(c1, fake_conn)
        self.assertIs(c2, fake_conn)
        self.assertEqual(mock_ctor.call_count, 1)
        self.assertEqual(fake_pool.get_connection.call_count, 2)
        db_mod.reset_connection_pool()

    def test_c1_discover_uses_consolidated_stats_and_no_duplicate_scan(self):
        self.app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        fetch_one_calls = []
        fetch_all_calls = []

        def fake_one(sql, params=None):
            fetch_one_calls.append(sql)
            return {
                'total_destinations': 300,
                'total_states': 32,
                'total_categories': 11,
                'total_budgets': 9,
            }

        def fake_all(sql, params=None):
            fetch_all_calls.append(sql)
            return []

        with patch('blueprints.public.fetch_one', side_effect=fake_one), \
             patch('blueprints.public.fetch_all', side_effect=fake_all):
            resp = self.client.get('/discover')
        self.assertEqual(resp.status_code, 200)
        # Single aggregate stats query and 4 distinct list queries (highlights, discoveries, state_counts, preview_rows)
        self.assertEqual(len(fetch_one_calls), 1)
        self.assertEqual(len(fetch_all_calls), 4)


if __name__ == '__main__':
    unittest.main()
