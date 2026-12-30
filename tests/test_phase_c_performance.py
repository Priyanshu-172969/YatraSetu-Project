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

    def test_c2_cards_and_collections_emit_responsive_webp_srcset(self):
        self.app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        sample = [{
            'serial_no': 1, 'destination_id': 15, 'place_name': 'Kedarnath Temple',
            'locality_city': 'Kedarnath', 'district': 'Rudraprayag',
            'state_ut': 'Uttarakhand', 'category': 'Shaiva Temple', 'description': 'Sacred Himalayan shrine.',
        }]
        with patch('blueprints.public.fetch_all', return_value=sample), \
             patch('blueprints.public.fetch_one', return_value={'total': 1}):
            r_list = self.client.get('/destinations')
        self.assertEqual(r_list.status_code, 200)
        html_list = r_list.get_data(as_text=True)
        self.assertIn('.webp 400w', html_list)
        self.assertIn('.webp 800w', html_list)
        self.assertIn('loading="lazy"', html_list)

        with patch('blueprints.public.fetch_all', return_value=sample):
            r_col = self.client.get('/collections')
        self.assertEqual(r_col.status_code, 200)
        self.assertIn('.webp 400w', r_col.get_data(as_text=True))

        with patch('blueprints.public.fetch_one', return_value=sample[0]), \
             patch('blueprints.public.fetch_all', return_value=[]):
            r_det = self.client.get('/destinations/15')
        self.assertEqual(r_det.status_code, 200)
        html_det = r_det.get_data(as_text=True)
        self.assertIn('.webp 800w', html_det)
        self.assertIn('fetchpriority="high"', html_det)


if __name__ == '__main__':
    unittest.main()
