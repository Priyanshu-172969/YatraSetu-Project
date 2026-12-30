"""
tests/test_phase_d_ux.py - Regression tests for Phase D UX and accessibility fixes (D1–D12).
"""

import unittest
from unittest.mock import patch
from app import create_app


class TestPhaseDUX(unittest.TestCase):

    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        self.client = self.app.test_client()

    def test_d1_combobox_replaces_datalist_and_auto_submit(self):
        sample_dest = [{
            'serial_no': 1, 'destination_id': 15, 'place_name': 'Kedarnath Temple',
            'locality_city': 'Kedarnath', 'district': 'Rudraprayag',
            'state_ut': 'Uttarakhand', 'category': 'Shaiva Temple',
        }]
        with patch('blueprints.public.fetch_all', return_value=sample_dest), \
             patch('blueprints.public.fetch_one', return_value={'total': 1}):
            r_list = self.client.get('/destinations')
            r_bud = self.client.get('/budgets')
        self.assertEqual(r_list.status_code, 200)
        self.assertNotIn('<datalist', r_list.get_data(as_text=True))
        self.assertIn('data-combobox-options=', r_list.get_data(as_text=True))
        self.assertEqual(r_bud.status_code, 200)
        self.assertNotIn('data-auto-submit=', r_bud.get_data(as_text=True))
        self.assertIn('data-combobox="true"', r_bud.get_data(as_text=True))

        with open('static/js/main.js', encoding='utf-8') as f:
            main_js = f.read()
        self.assertNotIn('data-auto-submit', main_js)

    def test_d2_budgets_page_shows_coverage_and_cards_hide_missing_budget_cta(self):
        items = [
            {'serial_no': 1, 'destination_id': 15, 'place_name': 'Kedarnath Temple', 'locality_city': 'Kedarnath',
             'district': 'Rudraprayag', 'state_ut': 'Uttarakhand', 'category': 'Shaiva Temple', 'has_budget': 1},
            {'serial_no': 2, 'destination_id': 72, 'place_name': 'Martand Sun Temple', 'locality_city': 'Anantnag',
             'district': 'Anantnag', 'state_ut': 'Jammu and Kashmir', 'category': 'Sun Temple', 'has_budget': 0},
        ]
        with patch('blueprints.public.fetch_all', return_value=items), \
             patch('blueprints.public.fetch_one', return_value={'total': 2}):
            r_list = self.client.get('/destinations')
        html = r_list.get_data(as_text=True)
        self.assertIn('/budgets?destination_id=15', html)
        self.assertNotIn('/budgets?destination_id=72', html)

        budget_sql = []
        def fake_all(sql, params=None):
            budget_sql.append(sql)
            return items[:1]
        with patch('blueprints.public.fetch_all', side_effect=fake_all), \
             patch('blueprints.public.fetch_one', return_value={'c': 300}):
            r_bud = self.client.get('/budgets')
        self.assertIn('INNER JOIN budget_estimates', budget_sql[0])
        self.assertIn('1 of 300 temples currently have indicative budgets.', r_bud.get_data(as_text=True))

    def test_d3_no_stale_140_or_non_temple_catalogue_copy(self):
        with patch('blueprints.public.fetch_one', return_value={
            'total': 0, 'total_destinations': 300, 'total_states': 32, 'total_categories': 11, 'total_budgets': 9,
        }), patch('blueprints.public.fetch_all', return_value=[]):
            disc = self.client.get('/discover').get_data(as_text=True)
            lst = self.client.get('/destinations').get_data(as_text=True)
            col = self.client.get('/collections').get_data(as_text=True)
        for body in (disc, lst, col):
            self.assertNotIn('140 research-backed', body)
            self.assertNotIn('wildlife reserves', body)
            self.assertNotIn('highland lakes', body)
        self.assertIn('300 research-backed temples across 32 States', disc)

    def test_d4_user_pages_hide_internal_phase_serial_range_and_prototype_labels(self):
        with patch('blueprints.public.fetch_one', return_value={
            'total': 0, 'total_destinations': 300, 'total_states': 32, 'total_categories': 11, 'total_budgets': 9,
        }), patch('blueprints.public.fetch_all', return_value=[]):
            disc = self.client.get('/discover').get_data(as_text=True)
            col = self.client.get('/collections').get_data(as_text=True)
        for label in ('Phase 1:', 'Phase 2:', 'Phase 3:', 'Phase 4:', 'Phase 1 •', 'Phase 4 •', 'Serial No.'):
            self.assertNotIn(label, disc)
            self.assertNotIn(label, col)

    def test_d5_mobile_auth_order_tab_nav_and_filter_toggle(self):
        with open('static/css/style.css', encoding='utf-8') as f:
            css = f.read()
        self.assertIn('order: 1;', css)
        self.assertIn('order: 2;', css)
        self.assertIn('flex-wrap: nowrap;', css)
        self.assertIn('overflow-x: auto;', css)
        self.assertIn('.filter-mobile-toggle', css)
        with patch('blueprints.public.fetch_all', return_value=[]), \
             patch('blueprints.public.fetch_one', return_value={'total': 0}):
            html = self.client.get('/destinations').get_data(as_text=True)
        self.assertIn('id="explorerFilterToggle"', html)
        self.assertIn('aria-controls="explorerFilterPanel"', html)

    def test_d6_window_pagination_renders_ellipses_for_large_sets(self):
        from app import pagination_window
        self.assertEqual(pagination_window(1, 1), [])
        self.assertEqual(pagination_window(1, 5), [1, 2, None, 5])
        self.assertEqual(pagination_window(10, 34), [1, None, 9, 10, 11, None, 34])
        self.assertEqual(pagination_window(34, 34), [1, None, 33, 34])
        sample = [{
            'serial_no': 1, 'destination_id': 15, 'place_name': 'Kedarnath Temple',
            'locality_city': 'Kedarnath', 'district': 'Rudraprayag',
            'state_ut': 'Uttarakhand', 'category': 'Shaiva Temple', 'has_budget': 1,
        }]
        with patch('blueprints.public.fetch_all', return_value=sample), \
             patch('blueprints.public.fetch_one', return_value={'total': 300}):
            html = self.client.get('/destinations?page=15').get_data(as_text=True)
        self.assertIn('page-ellipsis', html)
        self.assertIn('page=14', html)
        self.assertIn('page=16', html)
        self.assertIn('page=34', html)
        self.assertNotIn('page=20', html)

    def test_d7_escape_like_district_category_search_sort_and_related_state_first(self):
        from db import escape_like
        self.assertEqual(escape_like(r'100%_a\b'), r'100\%\_a\\b')
        seen_sql = []
        seen_params = []
        def fake_all(sql, params=None):
            seen_sql.append(sql)
            seen_params.append(params)
            return []
        with patch('blueprints.public.fetch_all', side_effect=fake_all), \
             patch('blueprints.public.fetch_one', return_value={'total': 0}):
            res = self.client.get('/destinations?q=100%25_test&sort=name_desc')
        self.assertEqual(res.status_code, 200)
        list_idx = next(i for i, s in enumerate(seen_sql) if 'c.district LIKE' in s)
        self.assertIn('c.category LIKE', seen_sql[list_idx])
        self.assertIn("ESCAPE '\\\\'", seen_sql[list_idx])
        self.assertIn('ORDER BY c.place_name DESC', seen_sql[list_idx])
        self.assertIn(r'%100\%\_test%', seen_params[list_idx])

        rel_sql = []
        def fake_rel_all(sql, params=None):
            rel_sql.append(sql)
            return []
        dest_row = {
            'serial_no': 1, 'destination_id': 15, 'place_name': 'Kedarnath Temple',
            'locality_city': 'Kedarnath', 'district': 'Rudraprayag',
            'state_ut': 'Uttarakhand', 'category': 'Shaiva Temple',
            'phase': 'Phase 1: Northern India', 'region_group': 'Northern India',
            'temple_tradition': 'Hindu', 'description': 'Shrine',
            'best_time_to_visit': '', 'how_to_reach': '', 'major_attractions': '',
            'entry_fee_text': '', 'opening_hours_text': '',
            'primary_official_source_url': 'https://badrinath-kedarnath.gov.in/',
            'supporting_source_urls': '', 'local_languages': 'Hindi', 'has_budget': 1,
        }
        with patch('blueprints.public.fetch_one', return_value=dest_row), \
             patch('blueprints.public.fetch_all', side_effect=fake_rel_all):
            r_det = self.client.get('/destinations/15')
        self.assertEqual(r_det.status_code, 200)
        self.assertIn('ORDER BY (state_ut = %s) DESC', rel_sql[0])

    def test_d8_trip_draft_retained_double_submit_guard_and_duplicate_stop_warning(self):
        from unittest.mock import MagicMock
        user = {
            'user_id': 11, 'display_name': 'Priya', 'email': 'p@example.com',
            'email_verified': 1, 'is_active': 1, 'session_version': 1, 'has_password': 1,
        }
        with self.client.session_transaction() as sess:
            sess['user_id'] = 11
            sess['user_session_version'] = 1
        with patch('services.auth_helpers.fetch_one', return_value=user), \
             patch('blueprints.trips.fetch_one', return_value={'c': 0}), \
             patch('blueprints.trips.fetch_all', side_effect=lambda q, p=None: [{'starting_city': 'New Delhi'}] if 'starting_city' in q and 'trip_plans' not in q else []):
            r = self.client.post('/trips/create', data={
                'trip_name': 'Retained Temple Trail',
                'starting_city': 'New Delhi',
                'planned_duration_days': '120',
                'notes': 'Keep my note',
            }, follow_redirects=True)
        html = r.get_data(as_text=True)
        self.assertIn('Retained Temple Trail', html)
        self.assertIn('Keep my note', html)

        fake_cur = MagicMock()
        fake_cur.fetchone.side_effect = [{'trip_id': 5}, {'c': 1}, {'stop_id': 99}, {'next_order': 2}]
        cm = MagicMock()
        cm.__enter__.return_value = fake_cur
        cm.__exit__.return_value = False
        with patch('services.auth_helpers.fetch_one', return_value=user), \
             patch('blueprints.trips.fetch_one', side_effect=[{'trip_id': 5}, {'destination_id': 15}]), \
             patch('blueprints.trips.get_db_cursor', return_value=cm):
            dup = self.client.post('/trips/5/stops/add', data={
                'destination_id': '15', 'planned_days': '2', 'stop_notes': '',
            }, follow_redirects=False)
        self.assertEqual(dup.status_code, 302)
        with self.client.session_transaction() as sess:
            flashes = ' '.join(m for _, m in sess.get('_flashes', []))
        self.assertIn('already appeared earlier', flashes)

        with open('static/js/main.js', encoding='utf-8') as f:
            self.assertIn('data-submitting', f.read().replace('dataset.submitting', 'data-submitting'))

    def test_d9_account_trips_redirects_to_unified_trips_view(self):
        user = {
            'user_id': 11, 'display_name': 'Priya', 'email': 'p@example.com',
            'email_verified': 1, 'is_active': 1, 'session_version': 1, 'has_password': 1,
        }
        with self.client.session_transaction() as sess:
            sess['user_id'] = 11
            sess['user_session_version'] = 1
        with patch('services.auth_helpers.fetch_one', return_value=user):
            resp = self.client.get('/account/trips?q=Kashi&origin=New+Delhi&page=2', follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertIn('/trips?', resp.headers['Location'])
        self.assertIn('q=Kashi', resp.headers['Location'])
        self.assertIn('page=2', resp.headers['Location'])

    def test_d10_unconfigured_oauth_buttons_hidden_on_login_and_register(self):
        with patch('blueprints.auth.is_google_configured', return_value=False), \
             patch('blueprints.auth.is_github_configured', return_value=False):
            login_html = self.client.get('/login').get_data(as_text=True)
            reg_html = self.client.get('/register').get_data(as_text=True)
        for html in (login_html, reg_html):
            self.assertNotIn('Setup Required', html)
            self.assertNotIn('oauth-btn-stack', html)
            self.assertNotIn('oauth-divider', html)

    def test_d11_collection_card_contrast_and_line_clamp(self):
        with open('static/css/style.css', encoding='utf-8') as f:
            css = f.read()
        self.assertIn('-webkit-line-clamp: 3;', css)
        block_start = css.index('.collection-card__eyebrow {')
        block = css[block_start:css.index('}', block_start)]
        self.assertNotIn('--ys-verm-400', block)
        self.assertIn('--ys-bone-100', block)

    def test_d12_progressbar_clamped_and_print_stylesheet_present(self):
        user = {
            'user_id': 11, 'display_name': 'Priya', 'email': 'p@example.com',
            'email_verified': 1, 'is_active': 1, 'session_version': 1, 'has_password': 1,
        }
        over_trip = {
            'trip_id': 7, 'trip_name': 'Overbooked Trip', 'starting_city': 'New Delhi',
            'planned_duration_days': 3, 'notes': '', 'created_at': None,
        }
        over_stops = [
            {'stop_id': 1, 'trip_id': 7, 'destination_id': 15, 'visit_order': 1, 'planned_days': 5,
             'stop_notes': '', 'place_name': 'Kedarnath Temple', 'locality_city': 'Kedarnath',
             'state_ut': 'Uttarakhand', 'category': 'Shaiva Temple'},
        ]
        with self.client.session_transaction() as sess:
            sess['user_id'] = 11
            sess['user_session_version'] = 1
        with patch('services.auth_helpers.fetch_one', return_value=user), \
             patch('blueprints.trips.fetch_one', return_value=over_trip), \
             patch('blueprints.trips.fetch_all', side_effect=[over_stops, []]):
            html = self.client.get('/trips/7').get_data(as_text=True)
        self.assertIn('aria-valuenow="3"', html)
        self.assertIn('aria-valuemax="3"', html)
        self.assertIn('over-allocated by 2 days', html)

        with open('static/css/style.css', encoding='utf-8') as f:
            self.assertIn('@media print', f.read())


if __name__ == '__main__':
    unittest.main()
