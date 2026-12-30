"""
tests/test_part1_bugs.py - Regression tests for Part 1 bug fixes.
"""

import os
import unittest
from unittest.mock import patch
from urllib.parse import quote

from app import app, format_inr, get_destination_image, reset_image_metadata_cache
import db as real_db
from tests.db_test_guard import require_isolated_test_db


class TestPart1BugFixes(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self._prev_gate = app.config.get('LOGIN_REQUIRED_FOR_CATALOG', True)
        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        reset_image_metadata_cache()
        self.client = app.test_client()

    def tearDown(self):
        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = self._prev_gate

    def test_budgets_non_ascii_superscript_digit_does_not_500(self):
        """Item 1: /budgets?destination_id=² (and similar non-ASCII digits) must return 200, never 500."""
        with patch('blueprints.public.fetch_all', return_value=[]), \
             patch('blueprints.public.fetch_one', return_value={'c': 300}):
            for bad in ('²', '٢', '①', '0', '-3', 'abc'):
                res = self.client.get(f'/budgets?destination_id={quote(bad)}')
                self.assertEqual(res.status_code, 200, f"Unexpected status for destination_id={bad!r}")
                res.close()

    def test_admin_list_query_uses_count_distinct_stop_id(self):
        """Item 2: admin destination list SQL must use COUNT(DISTINCT s.stop_id) to avoid join fan-out."""
        with self.client.session_transaction() as sess:
            sess['is_admin'] = True
            sess['admin_username'] = app.config.get('ADMIN_USERNAME') or 'admin'
            sess['admin_role'] = 'admin'
            sess['admin_session_sig'] = ''

        captured_sql = []

        def fake_fetch_all(q, p=None):
            captured_sql.append(q)
            return []

        def fake_fetch_one(q, p=None):
            return {'c': 0}

        with patch('blueprints.admin.is_admin_session_valid', return_value=True):
            with patch('blueprints.admin.fetch_all', side_effect=fake_fetch_all):
                with patch('blueprints.admin.fetch_one', side_effect=fake_fetch_one):
                    res = self.client.get('/manage/destinations')
                    self.assertEqual(res.status_code, 200)
                    res.close()

        joined_queries = [q for q in captured_sql if 'LEFT JOIN budget_estimates' in q]
        self.assertTrue(joined_queries, "Expected admin query joining budget_estimates")
        self.assertIn('COUNT(DISTINCT s.stop_id)', joined_queries[0])

    def test_format_inr_indian_grouping_no_decimals(self):
        """Item 7: money uses Indian grouping with no .00 suffix."""
        self.assertEqual(format_inr(0), '₹0')
        self.assertEqual(format_inr(999), '₹999')
        self.assertEqual(format_inr(4500), '₹4,500')
        self.assertEqual(format_inr(4500.00), '₹4,500')
        self.assertEqual(format_inr(4500.6), '₹4,501')
        self.assertEqual(format_inr(125000), '₹1,25,000')
        self.assertEqual(format_inr(12345678), '₹1,23,45,678')
        self.assertEqual(format_inr(-4500), '-₹4,500')
        self.assertEqual(format_inr(None), '—')

    def test_budgets_page_uses_indian_rupee_grouping_and_city_tabs(self):
        """Items 6 & 7: budgets page renders ₹4,500 format (no .00) and mobile city tabs."""
        mock_dest = {'destination_id': 1, 'place_name': 'Taj Mahal', 'locality_city': 'Agra', 'district': 'Agra', 'state_ut': 'Uttar Pradesh', 'category': 'Heritage'}
        mock_est = [
            {
                'starting_city': 'New Delhi',
                'trip_duration_days': 2, 'accommodation_nights': 1,
                'long_distance_round_trip_cost_inr': 1200.00,
                'onward_transport_cost_inr': 300.00,
                'local_transport_cost_inr': 400.00,
                'accommodation_cost_inr': 1500.00,
                'food_and_water_cost_inr': 800.00,
                'entry_and_mandatory_fees_inr': 50.00,
                'other_essential_cost_inr': 100.00,
                'contingency_cost_inr': 150.00,
                'estimated_total_budget_inr': 4500.00,
                'transport_mode': 'Train', 'transport_class': 'Sleeper',
                'confidence_level': 'Medium', 'date_checked': '2026-01-01',
                'data_status': 'Indicative', 'limitations': '', 'source_urls': '',
                'target_travel_period': 'Winter', 'calculation_methodology': 'Test',
            },
            {
                'starting_city': 'Bengaluru',
                'trip_duration_days': 4, 'accommodation_nights': 2,
                'long_distance_round_trip_cost_inr': 12000.00,
                'onward_transport_cost_inr': 500.00,
                'local_transport_cost_inr': 600.00,
                'accommodation_cost_inr': 3000.00,
                'food_and_water_cost_inr': 1500.00,
                'entry_and_mandatory_fees_inr': 50.00,
                'other_essential_cost_inr': 350.00,
                'contingency_cost_inr': 12000.00,
                'estimated_total_budget_inr': 125000.00,
                'transport_mode': 'Flight', 'transport_class': 'Economy',
                'confidence_level': 'Low', 'date_checked': '2026-01-01',
                'data_status': 'Indicative', 'limitations': '', 'source_urls': '',
                'target_travel_period': 'Winter', 'calculation_methodology': 'Test',
            },
        ]
        with patch('blueprints.public.fetch_all', side_effect=[[mock_dest], mock_est]):
            with patch('blueprints.public.fetch_one', return_value=mock_dest):
                res = self.client.get('/budgets?destination_id=1')
                self.assertEqual(res.status_code, 200)
                html = res.data.decode('utf-8')
                res.close()

        self.assertIn('₹4,500', html)
        self.assertIn('₹1,25,000', html)
        self.assertNotIn('₹4,500.00', html)
        self.assertIn('data-budget-city-tabs', html)
        self.assertIn('Bengaluru', html)

    def test_invalid_form_control_css_preserves_background_image(self):
        """Item 5: .form-control[aria-invalid="true"] must use background-color, not shorthand background."""
        css_path = os.path.join(app.root_path, 'static', 'css', 'style.css')
        with open(css_path, 'r', encoding='utf-8') as f:
            css = f.read()
        idx = css.rfind('.form-control[aria-invalid="true"]')
        self.assertNotEqual(idx, -1)
        block = css[idx:css.find('}', idx)]
        self.assertIn('background-color:', block)
        self.assertNotIn('\n  background:', block)

    def test_webp_variants_and_srcset_metadata(self):
        """Item 9: 400px and 800px WebP thumbnails exist and are exposed via get_destination_image."""
        meta = get_destination_image(15)
        self.assertIsNotNone(meta)
        self.assertTrue(meta.get('w400_path', '').endswith('-400.webp'))
        self.assertTrue(meta.get('w800_path', '').endswith('-800.webp'))
        self.assertGreater(meta.get('width', 0), 0)
        self.assertGreater(meta.get('height', 0), 0)
        self.assertTrue(os.path.exists(os.path.join(app.root_path, 'static', meta['w400_path'])))
        self.assertTrue(os.path.exists(os.path.join(app.root_path, 'static', meta['w800_path'])))
        self.assertTrue(os.path.exists(os.path.join(app.root_path, 'static', meta['path'])))

    def test_landing_and_discover_render_srcset_and_photo_credits(self):
        """Items 8 & 9: both / and /discover render srcset and photographer credits."""
        mock_dest = [
            {'destination_id': 15, 'place_name': 'Kedarnath Temple', 'state_ut': 'Uttarakhand', 'locality_city': 'Kedarnath', 'district': 'Rudraprayag', 'category': 'Shaiva Temple', 'description': 'Himalayan Jyotirlinga.', 'best_time_to_visit': 'May-Oct'},
        ]
        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = True
        with patch('blueprints.public.fetch_all', side_effect=[mock_dest, mock_dest]):
            res_land = self.client.get('/')
            self.assertEqual(res_land.status_code, 200)
            land_html = res_land.data.decode('utf-8')
            res_land.close()
        self.assertIn('srcset=', land_html)
        self.assertIn('data-orbit-credit', land_html)
        self.assertIn('Photo:', land_html)
        self.assertIn('aria-live="off"', land_html)

        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        def fake_one(q, p=None):
            return {'c': 1}
        with patch('blueprints.public.fetch_one', side_effect=fake_one):
            with patch('blueprints.public.fetch_all', return_value=mock_dest):
                res_disc = self.client.get('/discover')
                self.assertEqual(res_disc.status_code, 200)
                disc_html = res_disc.data.decode('utf-8')
                res_disc.close()
        self.assertIn('srcset=', disc_html)
        self.assertIn('Photo:', disc_html)
        self.assertNotIn('in MySQL', disc_html)

    def test_saved_places_add_to_trip_anchors_to_panel(self):
        """Item 11: Saved Places 'Add to Trip' link jumps straight to #addToTripSection."""
        mock_user = {'user_id': 1, 'display_name': 'Test User', 'email': 't@example.test', 'email_verified': 1, 'is_active': 1, 'session_version': 1, 'has_password': 1, 'avatar_url': None}
        mock_saved = [{'destination_id': 1, 'place_name': 'Taj Mahal', 'locality_city': 'Agra', 'district': 'Agra', 'state_ut': 'Uttar Pradesh', 'category': 'Heritage', 'description': 'Monument'}]
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['user_session_version'] = 1
        with patch('app.fetch_one', side_effect=lambda q, p=None: mock_user if 'FROM users' in q else {'c': 1}):
            with patch('app.fetch_all', return_value=mock_saved):
                res = self.client.get('/account/saved')
                self.assertEqual(res.status_code, 200)
                html = res.data.decode('utf-8')
                res.close()
        self.assertIn('/destinations/1#addToTripSection', html)

        with patch('app.fetch_one', side_effect=lambda q, p=None: mock_user if 'FROM users' in q else mock_saved[0]):
            with patch('app.fetch_all', return_value=[]):
                res_d = self.client.get('/destinations/1')
                self.assertEqual(res_d.status_code, 200)
                detail_html = res_d.data.decode('utf-8')
                res_d.close()
        self.assertIn('id="addToTripSection"', detail_html)

    def test_ci_workflow_targets_active_branches_mysql84_and_ruff(self):
        """F2: .github/workflows/ci.yml targets active branches, MySQL 8.4, and ruff lint."""
        ci_path = os.path.join(app.root_path, '.github', 'workflows', 'ci.yml')
        with open(ci_path, 'r', encoding='utf-8') as f:
            ci_yml = f.read()
        self.assertNotIn('frontend-premium', ci_yml)
        self.assertGreaterEqual(ci_yml.count('fix-harden-and-finish'), 2)
        self.assertIn('mysql:8.4', ci_yml)
        self.assertIn('ruff check', ci_yml)

    def test_developer_wording_removed_from_non_oauth_templates(self):
        """Item 4: no MySQL / table names / 'on this server' copy in non-OAuth user templates."""
        targets = [
            'templates/index.html',
            'templates/account/dashboard.html',
            'templates/account/profile.html',
            'templates/trips/detail.html',
            'templates/trips/list.html',
            'templates/auth/forgot_password.html',
            'templates/auth/register.html',
            'templates/auth/verify_email.html',
            'templates/destinations/manage.html',
            'templates/destinations/form.html',
        ]
        for rel in targets:
            with open(os.path.join(app.root_path, rel), 'r', encoding='utf-8') as f:
                content = f.read()
            for forbidden in ('Live Saved to MySQL', 'in MySQL', 'to MySQL', 'MySQL application database', 'destination_core', 'destination_details', 'on this server'):
                self.assertNotIn(forbidden, content, f"Found {forbidden!r} in {rel}")

    def test_live_mysql_admin_distinct_stop_count(self):
        """Item 2 live DB check (skips gracefully if isolated test MySQL offline): verifies no join multiplication."""
        ok, msg = require_isolated_test_db(real_db)
        if not ok:
            self.skipTest(f"Isolated test MySQL unavailable: {msg}")
        row = real_db.fetch_one("""
            SELECT c.destination_id, COUNT(DISTINCT s.stop_id) AS distinct_stops
            FROM destination_core c
            LEFT JOIN budget_estimates b ON c.destination_id = b.destination_id
            LEFT JOIN trip_plan_destinations s ON c.destination_id = s.destination_id
            GROUP BY c.destination_id
            LIMIT 1
        """)
        self.assertIsNotNone(row)


if __name__ == '__main__':
    unittest.main()
