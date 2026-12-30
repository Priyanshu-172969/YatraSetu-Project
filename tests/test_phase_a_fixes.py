"""
tests/test_phase_a_fixes.py - Regression tests for Phase A critical bug fixes (A2–A10).
"""

import unittest
from unittest.mock import MagicMock, patch
from werkzeug.security import generate_password_hash
from app import create_app


class TestPhaseAFixes(unittest.TestCase):

    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.app.config['ADMIN_USERNAME'] = 'admin'
        self.app.config['ADMIN_PASSWORD_HASH'] = generate_password_hash('AdminPass!2026')
        self.client = self.app.test_client()

    def _admin_login(self):
        return self.client.post('/admin/login', data={'username': 'admin', 'password': 'AdminPass!2026'})

    def test_a2_admin_delete_archives_instead_of_hard_delete(self):
        executed = []
        with patch('blueprints.admin.fetch_all', return_value=[]), \
             patch('blueprints.admin.fetch_one', return_value={'place_name': 'Test Temple', 'is_active': 1}), \
             patch('blueprints.admin.execute_query', side_effect=lambda sql, params=None: executed.append((sql, params))):
            self._admin_login()
            resp = self.client.post('/destinations/99/delete')
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(executed)
        sql, params = executed[0]
        self.assertIn('UPDATE destination_core', sql)
        self.assertIn('is_active = 0', sql)
        self.assertIn('serial_no = NULL', sql)
        self.assertNotIn('DELETE FROM', sql.upper())

    def test_a2_admin_restore_reactivates_with_next_serial(self):
        executed = []
        fake_cur = MagicMock()
        fake_cur.fetchone.return_value = {'next_sn': 301}
        fake_cur.execute.side_effect = lambda sql, params=None: executed.append((sql, params))
        cm = MagicMock()
        cm.__enter__.return_value = fake_cur
        cm.__exit__.return_value = False

        with patch('blueprints.admin.fetch_one', return_value={'place_name': 'Test Temple', 'is_active': 0}), \
             patch('blueprints.admin.get_db_cursor', return_value=cm):
            self._admin_login()
            resp = self.client.post('/destinations/99/restore')
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(any('is_active = 1' in sql and params == (301, 99) for sql, params in executed))

    def test_a2_saved_places_query_excludes_archived_rows(self):
        seen_sql = []
        def fake_fetch_one(sql, params=None):
            seen_sql.append(sql)
            if 'FROM users' in sql:
                return {'user_id': 7, 'display_name': 'T', 'email': 't@example.com', 'email_verified': 1, 'is_active': 1, 'session_version': 1, 'avatar_url': None, 'pending_email': None, 'password_hash': 'x', 'created_at': None, 'last_login_at': None}
            return {'c': 0}
        def fake_fetch_all(sql, params=None):
            seen_sql.append(sql)
            return []
        with self.client.session_transaction() as sess:
            sess['user_id'] = 7
            sess['user_session_version'] = 1
        with patch('services.auth_helpers.fetch_one', side_effect=fake_fetch_one), \
             patch('blueprints.account.fetch_one', side_effect=fake_fetch_one), \
             patch('blueprints.account.fetch_all', side_effect=fake_fetch_all):
            resp = self.client.get('/account/saved')
        self.assertEqual(resp.status_code, 200)
        saved_queries = [q for q in seen_sql if 'saved_destinations' in q]
        self.assertTrue(saved_queries)
        for q in saved_queries:
            self.assertIn('is_active = 1', q)

    def test_a3_non_ascii_csrf_and_admin_login_return_4xx_not_500(self):
        csrf_app = create_app()
        csrf_app.config['TESTING'] = True
        csrf_app.config['WTF_CSRF_ENABLED'] = True
        csrf_app.config['ADMIN_USERNAME'] = 'admin'
        csrf_app.config['ADMIN_PASSWORD_HASH'] = generate_password_hash('AdminPass!2026')
        c = csrf_app.test_client()
        with c.session_transaction() as sess:
            sess['_csrf_token'] = 'ascii-csrf-token-123'
        resp = c.post('/login', data={'csrf_token': 'नॉन-आस्की-टोकन', 'email': 'a@b.com', 'password': 'x'})
        self.assertEqual(resp.status_code, 400)

        # Non-ASCII admin username must return 401, never 500
        resp2 = c.post('/admin/login', data={'csrf_token': 'ascii-csrf-token-123', 'username': 'प्रशासक', 'password': 'wrong'})
        self.assertEqual(resp2.status_code, 401)

    def test_a4_401_page_distinguishes_traveller_vs_admin_routes(self):
        # Unauthenticated traveller POST returns traveller sign-in 401, not admin message
        resp_user = self.client.post('/trips/create', data={'trip_name': 'Expired'})
        self.assertEqual(resp_user.status_code, 401)
        html_user = resp_user.get_data(as_text=True)
        self.assertIn('Sign In Required', html_user)
        self.assertNotIn('Administrator Authentication Required', html_user)

        # Unauthenticated admin route still displays admin 401
        resp_admin = self.client.post('/destinations/1/delete')
        self.assertEqual(resp_admin.status_code, 401)
        self.assertIn('Administrator Authentication Required', resp_admin.get_data(as_text=True))

    def test_a5_saved_limit_json_and_js_error_surface(self):
        fake_cur = MagicMock()
        fake_cur.fetchone.side_effect = [None, {'user_id': 7}, {'c': 200}]
        cm = MagicMock()
        cm.__enter__.return_value = fake_cur
        cm.__exit__.return_value = False
        user_row = {'user_id': 7, 'display_name': 'T', 'email': 't@example.com', 'email_verified': 1, 'is_active': 1, 'session_version': 1, 'avatar_url': None, 'pending_email': None, 'has_password': 1, 'created_at': None, 'last_login_at': None}
        with self.client.session_transaction() as sess:
            sess['user_id'] = 7
            sess['user_session_version'] = 1
        with patch('services.auth_helpers.fetch_one', return_value=user_row), \
             patch('blueprints.account.fetch_one', return_value={'destination_id': 15, 'place_name': 'Kedarnath'}), \
             patch('blueprints.account.get_db_cursor', return_value=cm):
            resp = self.client.post('/account/saved/toggle/15', headers={'X-Requested-With': 'fetch', 'Accept': 'application/json'})
        self.assertEqual(resp.status_code, 400)
        self.assertIn('maximum of 200', resp.get_json()['error'])
        # Confirm v3.js reads JSON error payload before throwing on non-OK status
        with open('static/js/v3.js', encoding='utf-8') as f:
            js = f.read()
        self.assertIn('resp.json()', js)
        self.assertIn('data && data.error', js)
        self.assertIn('savedEmptyState', js)
        self.assertIn('data-saved-count', js)

    def test_a6_sample_queries_sql_runs_cleanly_and_rolls_back(self):
        import os
        import db as real_db
        from tests.db_test_guard import require_isolated_test_db
        ok, info = require_isolated_test_db(real_db)
        if not ok:
            self.skipTest(f"Isolated test MySQL unavailable: {info}")
        with open(os.path.join('sql', 'sample_queries.sql'), encoding='utf-8') as f:
            sql_text = f.read()
        # No uncommented USE statement
        active_lines = [ln for ln in sql_text.splitlines() if ln.strip() and not ln.strip().startswith('--')]
        self.assertFalse(any(ln.strip().upper().startswith('USE ') for ln in active_lines))
        before_cnt = real_db.fetch_one("SELECT COUNT(*) AS c FROM destination_core")['c']
        before_trip_cnt = real_db.fetch_one("SELECT COUNT(*) AS c FROM trip_plans")['c']
        conn = real_db.get_db_connection(include_database=True)
        try:
            cur = conn.cursor()
            statements = [s.strip() for s in '\n'.join(active_lines).split(';') if s.strip()]
            for stmt in statements:
                cur.execute(stmt)
                if cur.with_rows:
                    cur.fetchall()
            cur.close()
        finally:
            conn.close()
        after_cnt = real_db.fetch_one("SELECT COUNT(*) AS c FROM destination_core")['c']
        after_trip_cnt = real_db.fetch_one("SELECT COUNT(*) AS c FROM trip_plans")['c']
        self.assertEqual(before_cnt, after_cnt)
        self.assertEqual(before_trip_cnt, after_trip_cnt)

    def test_a7_console_email_backend_works_in_dev_and_refused_in_prod(self):
        import io
        from contextlib import redirect_stdout
        from config import Config
        from services.email_service import is_email_configured, send_verification_email

        dev_app = create_app()
        dev_app.config.update(EMAIL_BACKEND='console', IS_PRODUCTION=False, SMTP_HOST='', SMTP_FROM_EMAIL='')
        buf = io.StringIO()
        with dev_app.app_context(), redirect_stdout(buf):
            self.assertTrue(is_email_configured())
            res = send_verification_email('dev@example.com', 'Dev User', 'http://127.0.0.1:5000/verify-email/abc123')
        self.assertTrue(res['sent'])
        self.assertEqual(res.get('backend'), 'console')
        self.assertIn('/verify-email/abc123', buf.getvalue())

        # Production startup must refuse console backend
        old_prod, old_backend = Config.IS_PRODUCTION, Config.EMAIL_BACKEND
        try:
            Config.IS_PRODUCTION = True
            Config.EMAIL_BACKEND = 'console'
            with self.assertRaises(RuntimeError) as ctx:
                Config.validate_production_config()
            self.assertIn('console', str(ctx.exception).lower())
        finally:
            Config.IS_PRODUCTION, Config.EMAIL_BACKEND = old_prod, old_backend

    def test_a8_next_preserved_through_register_and_verify_email(self):
        from datetime import datetime, timedelta, timezone
        from urllib.parse import parse_qs, urlparse
        captured = {}
        fake_cur = MagicMock()
        fake_cur.lastrowid = 42
        cm = MagicMock()
        cm.__enter__.return_value = fake_cur
        cm.__exit__.return_value = False

        def capture_email(app_obj, fn, *args, **kwargs):
            return fn(*args, **kwargs)

        def record_verify(to_email, name, verify_url, expires_hours=24):
            captured['url'] = verify_url
            return {'sent': True, 'configured': True}

        with patch('blueprints.auth.fetch_one', return_value=None), \
             patch('blueprints.auth.get_db_cursor', return_value=cm), \
             patch('blueprints.auth.send_email_async', side_effect=capture_email), \
             patch('blueprints.auth.send_verification_email', side_effect=record_verify):
            resp = self.client.post('/register', data={
                'display_name': 'Asha Devi',
                'email': 'asha@example.com',
                'password': 'StrongPassword123!',
                'confirm_password': 'StrongPassword123!',
                'accept_terms': 'on',
                'next': '/destinations/20',
            })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(parse_qs(urlparse(captured['url']).query).get('next'), ['/destinations/20'])

        # Simulate clicking GET -> POST verification link carrying next
        token = 'a' * 32
        future = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(tzinfo=None)
        fake_cur2 = MagicMock()
        fake_cur2.fetchone.return_value = {'token_id': 1, 'user_id': 42, 'purpose': 'email_verify', 'target_email': None, 'expires_at': future, 'used_at': None}
        fake_cur2.rowcount = 1
        cm2 = MagicMock()
        cm2.__enter__.return_value = fake_cur2
        cm2.__exit__.return_value = False
        with patch('blueprints.auth.get_db_cursor', return_value=cm2):
            v_resp = self.client.post(f'/verify-email/{token}', data={'next': '/destinations/20'})
        self.assertEqual(v_resp.status_code, 302)
        parsed = urlparse(v_resp.headers['Location'])
        self.assertEqual(parsed.path, '/login')
        self.assertEqual(parse_qs(parsed.query).get('next'), ['/destinations/20'])

    def test_a9_duplicate_registration_hashes_and_sends_async_notice(self):
        dispatched = []
        with patch('blueprints.auth.fetch_one', return_value={'user_id': 9, 'display_name': 'Existing'}), \
             patch('blueprints.auth.hash_password', return_value='scrypt:dummy') as mock_hash, \
             patch('blueprints.auth.send_email_async', side_effect=lambda app_obj, fn, *a, **kw: dispatched.append((fn.__name__, a))):
            resp = self.client.post('/register', data={
                'display_name': 'Existing',
                'email': 'existing@example.com',
                'password': 'StrongPassword123!',
                'confirm_password': 'StrongPassword123!',
                'accept_terms': 'on',
            })
        self.assertEqual(resp.status_code, 302)
        mock_hash.assert_called_once()
        self.assertEqual(len(dispatched), 1)
        self.assertEqual(dispatched[0][0], 'send_existing_account_notice')
        self.assertEqual(dispatched[0][1][0], 'existing@example.com')

    def test_a10_admin_create_derives_phase_region_and_enforces_lists_and_lengths(self):
        self._admin_login()
        base_form = {
            'place_name': 'Sri Test Temple',
            'locality_city': 'Madurai',
            'district': 'Madurai',
            'state_ut': 'Tamil Nadu',
            'category': 'Shaiva Temple',
            'temple_tradition': 'Hindu - Shaiva',
            'description': 'Historic stone shrine.',
            'best_time_to_visit': 'Oct to Mar',
            'how_to_reach': 'By rail and road.',
            'major_attractions': 'Main gopuram',
            'entry_fee_text': 'Free general entry',
            'opening_hours_text': '6 AM to 8 PM',
            'primary_official_source_url': 'https://www.tamilnadutourism.tn.gov.in/',
            'supporting_source_urls': '',
            'local_languages': 'Tamil, English',
        }
        # Reject invalid state
        bad_state = {**base_form, 'state_ut': 'Narnia'}
        self.assertEqual(self.client.post('/destinations/new', data=bad_state).status_code, 400)
        # Reject invalid category
        bad_cat = {**base_form, 'category': 'Water Park'}
        self.assertEqual(self.client.post('/destinations/new', data=bad_cat).status_code, 400)
        # Reject over-length place_name (>150 chars)
        long_name = {**base_form, 'place_name': 'A' * 151}
        self.assertEqual(self.client.post('/destinations/new', data=long_name).status_code, 400)

        # Valid Tamil Nadu temple derives Phase 3: Southern India / Southern India
        captured_sql = []
        fake_cur = MagicMock()
        fake_cur.fetchone.return_value = {'next_sn': 301}
        fake_cur.lastrowid = 999
        fake_cur.execute.side_effect = lambda sql, params=None: captured_sql.append((sql, params))
        cm = MagicMock()
        cm.__enter__.return_value = fake_cur
        cm.__exit__.return_value = False
        with patch('blueprints.admin.get_db_cursor', return_value=cm):
            resp = self.client.post('/destinations/new', data=base_form)
        self.assertEqual(resp.status_code, 302)
        insert_core = next(p for s, p in captured_sql if 'INSERT INTO destination_core' in s)
        self.assertIn('Phase 3: Southern India', insert_core)
        self.assertIn('Southern India', insert_core)


if __name__ == '__main__':
    unittest.main()
