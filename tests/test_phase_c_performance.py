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

    def test_c1_connection_pool_waits_briefly_when_exhausted(self):
        db_mod.reset_connection_pool()
        fake_conn = MagicMock()
        fake_pool = MagicMock()
        fake_pool.get_connection.side_effect = [
            db_mod.PoolError('Failed getting connection; pool exhausted'),
            db_mod.PoolError('Failed getting connection; pool exhausted'),
            fake_conn,
        ]
        try:
            with patch('db.pooling.MySQLConnectionPool', return_value=fake_pool), \
                 patch.dict('os.environ', {'MYSQL_POOL_WAIT_TIMEOUT': '0.5'}), \
                 patch('db.time.sleep') as mock_sleep:
                conn = db_mod.get_db_connection(include_database=True)
            self.assertIs(conn, fake_conn)
            self.assertEqual(fake_pool.get_connection.call_count, 3)
            self.assertEqual(mock_sleep.call_count, 2)
        finally:
            db_mod.reset_connection_pool()

    def test_c1_connection_pool_fails_after_exhaustion_timeout(self):
        db_mod.reset_connection_pool()
        fake_pool = MagicMock()
        fake_pool.get_connection.side_effect = db_mod.PoolError('Failed getting connection; pool exhausted')
        try:
            with patch('db.pooling.MySQLConnectionPool', return_value=fake_pool), \
                 patch.dict('os.environ', {'MYSQL_POOL_WAIT_TIMEOUT': '0.02'}):
                with self.assertRaises(db_mod.DatabaseConnectionError):
                    db_mod.get_db_connection(include_database=True)
        finally:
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
        self.assertRegex(html_list, r'\.webp\?v=[0-9a-f]+ 400w')
        self.assertRegex(html_list, r'\.webp\?v=[0-9a-f]+ 800w')
        self.assertIn('loading="lazy"', html_list)

        with patch('blueprints.public.fetch_all', return_value=sample):
            r_col = self.client.get('/collections')
        self.assertEqual(r_col.status_code, 200)
        self.assertRegex(r_col.get_data(as_text=True), r'\.webp\?v=[0-9a-f]+ 400w')

        with patch('blueprints.public.fetch_one', return_value=sample[0]), \
             patch('blueprints.public.fetch_all', return_value=[]):
            r_det = self.client.get('/destinations/15')
        self.assertEqual(r_det.status_code, 200)
        html_det = r_det.get_data(as_text=True)
        self.assertRegex(html_det, r'\.webp\?v=[0-9a-f]+ 800w')
        self.assertIn('fetchpriority="high"', html_det)

    def test_c3_static_versioning_immutable_cache_and_gzip(self):
        import gzip
        import re
        with patch('blueprints.public.fetch_all', return_value=[]):
            page = self.client.get('/', headers={'Accept-Encoding': 'gzip'})
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.headers.get('Content-Encoding'), 'gzip')
        self.assertIn('Accept-Encoding', page.headers.get('Vary', ''))
        html = gzip.decompress(page.data).decode('utf-8')
        m = re.search(r'href="(/static/css/style\.css\?v=[0-9a-f]+)"', html)
        self.assertIsNotNone(m)

        css_res = self.client.get(m.group(1), headers={'Accept-Encoding': 'gzip'})
        self.assertEqual(css_res.status_code, 200)
        self.assertEqual(css_res.headers.get('Content-Encoding'), 'gzip')
        self.assertIn('immutable', css_res.headers.get('Cache-Control', ''))
        self.assertIn('max-age=31536000', css_res.headers.get('Cache-Control', ''))

        # Binary WebP must NOT be gzipped
        with self.client.get('/static/images/destinations/15-kedarnath-temple-400.webp?v=test',
                             headers={'Accept-Encoding': 'gzip'}) as img_res:
            if img_res.status_code == 200:
                self.assertNotEqual(img_res.headers.get('Content-Encoding'), 'gzip')

    def test_c4_discover_shows_first_6_collections_with_total_link(self):
        self.app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        with patch('blueprints.public.fetch_one', return_value={
            'total_destinations': 300, 'total_states': 32, 'total_categories': 11, 'total_budgets': 9,
        }), patch('blueprints.public.fetch_all', return_value=[]):
            resp = self.client.get('/discover')
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertEqual(html.count('class="collection-figure"'), 6)
        self.assertIn('View all 29 collections', html)


if __name__ == '__main__':
    unittest.main()
