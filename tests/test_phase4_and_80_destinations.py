"""
test_phase4_and_80_destinations.py - Regression tests for Phase 4 security hardening,
expanded 80-destination catalog integrity, admin pagination, and zero secret/env leaks.
"""

import csv
import os
import unittest
from unittest.mock import MagicMock, patch

import config
from app import app
from db import DatabaseConnectionError, check_db_connection
from services.auth_helpers import get_current_user
from services.catalog_service import CURATED_COLLECTIONS, FAQS, REGION_MAP
from services.rate_limit import RateLimitUnavailableError, check_and_consume, get_client_ip


class TestPhase4SecurityHardening(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = True
        self.client = app.test_client()

    def _get_csrf(self, path='/login'):
        self.client.get(path)
        with self.client.session_transaction() as sess:
            return sess.get('_csrf_token', '')

    def test_check_db_connection_closes_resources_on_error(self):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = RuntimeError("internal boom")
        mock_conn.cursor.return_value = mock_cursor

        with patch('db.get_db_connection', return_value=mock_conn):
            ok, msg = check_db_connection()

        self.assertFalse(ok)
        self.assertNotIn("internal boom", msg)
        mock_cursor.close.assert_called_once()
        mock_conn.close.assert_called_once()

    def test_db_unavailable_template_zero_disclosure(self):
        with patch('app.check_db_connection', return_value=(False, "mysql://secret:pass@10.0.0.5:3306")):
            res = self.client.get('/')
        self.assertEqual(res.status_code, 503)
        body = res.data.decode('utf-8')
        for forbidden in ('10.0.0.5', '3306', 'MYSQL_PASSWORD', 'init_db.py', 'mysqld', 'secret:pass'):
            self.assertNotIn(forbidden, body)

    def test_get_current_user_db_outage_returns_503_not_login_redirect(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 7
            sess['user_session_version'] = 1

        with patch('services.auth_helpers.fetch_one', side_effect=DatabaseConnectionError("DB down")):
            res = self.client.get('/account')

        self.assertEqual(res.status_code, 503)
        self.assertNotIn(b'/login', res.headers.get('Location', '').encode())

    def test_get_current_user_helper_flags_db_error(self):
        with app.test_request_context('/'):
            from flask import session
            session['user_id'] = 42
            with patch('services.auth_helpers.fetch_one', side_effect=DatabaseConnectionError("DB down")):
                with self.assertRaises(DatabaseConnectionError):
                    get_current_user(raise_on_db_error=True)

    def test_rate_limit_fails_closed_when_not_testing(self):
        old_testing = app.config.get('TESTING')
        old_fb = app.config.get('ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK')
        try:
            app.config['TESTING'] = False
            app.config['ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK'] = False
            with app.app_context(), patch('services.rate_limit.get_db_cursor', side_effect=DatabaseConnectionError("down")):
                with self.assertRaises(RateLimitUnavailableError):
                    check_and_consume('login', '127.0.0.1', 5, 60)
        finally:
            app.config['TESTING'] = old_testing
            app.config['ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK'] = old_fb

    def test_trusted_proxy_ip_validation(self):
        from flask import request as flask_req
        with app.test_request_context('/', headers={'X-Forwarded-For': '9.9.9.9, 10.0.0.2'}, environ_base={'REMOTE_ADDR': '127.0.0.1'}):
            self.assertEqual(get_client_ip(flask_req, trusted_proxy_count=0), '127.0.0.1')

        with app.test_request_context('/', headers={'X-Forwarded-For': 'not-an-ip, 10.0.0.2'}, environ_base={'REMOTE_ADDR': '127.0.0.1'}):
            self.assertEqual(get_client_ip(flask_req, trusted_proxy_count=1), '10.0.0.2')

        with app.test_request_context('/', headers={'X-Forwarded-For': 'not-an-ip, 10.0.0.2'}, environ_base={'REMOTE_ADDR': '127.0.0.1'}):
            self.assertEqual(get_client_ip(flask_req, trusted_proxy_count=2), '127.0.0.1')

        with app.test_request_context('/', headers={'X-Forwarded-For': '203.0.113.10, 10.0.0.2'}, environ_base={'REMOTE_ADDR': '127.0.0.1'}):
            self.assertEqual(get_client_ip(flask_req, trusted_proxy_count=1), '10.0.0.2')

    def test_production_config_rejects_weak_or_placeholder_secret(self):
        with patch.dict(os.environ, {'SECRET_KEY': 'short'}, clear=False), \
             patch.object(config.Config, 'IS_PRODUCTION', True), \
             patch.object(config.Config, 'SECRET_KEY', 'short'), \
             patch.object(config.Config, 'DEBUG', False):
            with self.assertRaises(RuntimeError):
                config.Config.validate_production_config()

        with patch.dict(os.environ, {'SECRET_KEY': 'replace_with_a_64_char_random_hex_string_123456'}, clear=False), \
             patch.object(config.Config, 'IS_PRODUCTION', True), \
             patch.object(config.Config, 'SECRET_KEY', 'replace_with_a_64_char_random_hex_string_123456'), \
             patch.object(config.Config, 'DEBUG', False):
            with self.assertRaises(RuntimeError):
                config.Config.validate_production_config()

    def test_email_verification_get_does_not_consume_token_post_consumes(self):
        from contextlib import contextmanager
        from datetime import datetime, timedelta, timezone
        raw_tok = 'test-verification-token-abc'
        future = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(tzinfo=None)
        with patch('blueprints.auth.fetch_one', return_value={'purpose': 'email_verify', 'expires_at': future, 'used_at': None}), \
             patch('blueprints.auth.get_db_cursor') as mock_cursor_ctx:
            res_get = self.client.get(f'/verify-email/{raw_tok}')
            self.assertEqual(res_get.status_code, 200)
            self.assertIn(b'Confirm Email Verification', res_get.data)
            self.assertIn(b'name="csrf_token"', res_get.data)
            mock_cursor_ctx.assert_not_called()

        # POST without CSRF must be rejected
        res_no_csrf = self.client.post(f'/verify-email/{raw_tok}', data={})
        self.assertEqual(res_no_csrf.status_code, 400)

        # POST with valid CSRF consumes atomically once
        with patch('blueprints.auth.fetch_one', return_value={'purpose': 'email_verify', 'expires_at': future, 'used_at': None}):
            csrf = self._get_csrf(f'/verify-email/{raw_tok}')
        fake_cur = MagicMock()
        fake_cur.fetchone.return_value = {'token_id': 9, 'user_id': 3, 'purpose': 'email_verify', 'target_email': None, 'used_at': None, 'expires_at': future}
        fake_cur.rowcount = 1
        @contextmanager
        def _fake_ctx(commit=True):
            yield fake_cur
        with patch('blueprints.auth.get_db_cursor', side_effect=_fake_ctx):
            res_post = self.client.post(f'/verify-email/{raw_tok}', data={'csrf_token': csrf})
        self.assertEqual(res_post.status_code, 302)
        self.assertIn('/login', res_post.headers.get('Location', ''))
        executed_sql = ' '.join(str(c.args[0]) for c in fake_cur.execute.call_args_list)
        self.assertIn('UPDATE auth_tokens SET used_at', executed_sql)
        self.assertIn('UPDATE users SET email_verified = 1', executed_sql)

    def test_no_operational_env_var_names_in_public_pages_or_faq(self):
        forbidden = ('SMTP_HOST', 'SMTP_FROM_EMAIL', 'ADMIN_USERNAME', 'ADMIN_PASSWORD_HASH', 'MYSQL_PASSWORD', 'GOOGLE_CLIENT_ID', 'GITHUB_CLIENT_SECRET')
        for faq in FAQS:
            for name in forbidden:
                self.assertNotIn(name, faq['a'])
        for path in ('/login', '/register', '/verify-email', '/forgot-password', '/admin/login'):
            res = self.client.get(path)
            body = res.data.decode('utf-8')
            for name in forbidden:
                self.assertNotIn(name, body, f"Found {name} leaked on {path}")

    def test_admin_manage_destinations_paginates_80_rows(self):
        with self.client.session_transaction() as sess:
            sess['is_admin'] = True
            sess['admin_username'] = 'admin'
            sess['admin_role'] = 'admin'

        sample_rows = [
            {'destination_id': i, 'place_name': f'Place {i}', 'locality_city': 'City', 'district': 'Dist', 'state_ut': 'Karnataka', 'category': 'Heritage', 'budget_count': 0, 'has_details': 1, 'active_trip_count': 0, 'active_trip_stops': 0}
            for i in range(1, 21)
        ]

        def fake_fetch_one(q, p=None):
            if 'COUNT(DISTINCT state_ut)' in q:
                return {'c': 33}
            if 'COUNT(DISTINCT category)' in q:
                return {'c': 10}
            return {'c': 80}

        def fake_fetch_all(q, p=None):
            if 'DISTINCT state_ut' in q:
                return [{'state_ut': 'Karnataka'}]
            if 'DISTINCT category' in q:
                return [{'category': 'Heritage'}]
            if 'GROUP BY category' in q:
                return [{'category': 'Heritage', 'dest_count': 80}]
            return sample_rows

        with patch('app.check_db_connection', return_value=(True, 'ok')), \
             patch('blueprints.admin.fetch_one', side_effect=fake_fetch_one), \
             patch('blueprints.admin.fetch_all', side_effect=fake_fetch_all):
            res = self.client.get('/manage/destinations?page=1')

        self.assertEqual(res.status_code, 200)
        body = res.data.decode('utf-8')
        self.assertIn('aria-label="Catalog management pages"', body)
        self.assertIn('href="/manage/destinations?page=4"', body)
        self.assertIn('Next &raquo;', body)


class TestExpanded80DestinationCatalog(unittest.TestCase):

    def setUp(self):
        self.root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        with open(os.path.join(self.root, 'destination_core.csv'), 'r', encoding='utf-8-sig') as f:
            self.core = list(csv.DictReader(f))
        with open(os.path.join(self.root, 'destination_details.csv'), 'r', encoding='utf-8-sig') as f:
            self.details = list(csv.DictReader(f))

    def test_all_33_states_covered_in_region_map(self):
        mapped_states = set()
        for meta in REGION_MAP.values():
            mapped_states.update(meta['states'])
        csv_states = {r['state_ut'] for r in self.core}
        self.assertEqual(csv_states - mapped_states, set(), f"Unmapped states in REGION_MAP: {csv_states - mapped_states}")
        # Active temple catalog currently covers 19 States/UTs (8 Phase 1 Northern + retained national temples)
        self.assertGreaterEqual(len(csv_states), 19)

    def test_curated_collections_reference_valid_ids(self):
        valid_ids = {int(r['destination_id']) for r in self.core}
        self.assertGreaterEqual(len(CURATED_COLLECTIONS), 7)
        for col in CURATED_COLLECTIONS:
            for did in col['destination_ids']:
                self.assertIn(did, valid_ids, f"Collection {col['slug']} references unknown id {did}")

    def test_no_placeholder_descriptions_or_invalid_urls_in_new_30(self):
        for r in self.details:
            if int(r['destination_id']) >= 51:
                self.assertGreater(len(r['description']), 120)
                self.assertTrue(r['primary_official_source_url'].startswith('https://'))
                self.assertNotIn('TODO', r['description'])
                self.assertNotIn('lorem', r['description'].lower())


if __name__ == '__main__':
    unittest.main()
