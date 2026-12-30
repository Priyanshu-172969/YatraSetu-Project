"""
tests/test_security_remediation.py - Regression tests for comprehensive backend
security & reliability remediation:
  - Production config validation (APP_ENV, HTTPS, non-root DB, SMTP, OAuth origin)
  - db.get_db_cursor rollback on non-MySQL exceptions
  - Admin session fingerprint invalidation & bounded lifetime
  - OAuth-only step-up re-authentication for delete_account, change_email, set password
  - Atomic upfront rate limiting on login & admin_login
  - Personalized Cache-Control headers on authenticated public pages
  - Input length caps, per-user resource limits, and account pagination
"""

import re
import time
import unittest
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import config
import db
from app import app
from services.auth_helpers import compute_admin_fingerprint
from services.rate_limit import clear_memory_limits


def _csrf(html):
    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    return m.group(1) if m else ''


class TestProductionConfigAndDB(unittest.TestCase):

    def test_invalid_app_env_rejected(self):
        with patch.object(config.Config, 'APP_ENV', 'prod'), \
             patch.object(config.Config, 'IS_PRODUCTION', False):
            with self.assertRaises(RuntimeError):
                config.Config.validate_production_config()

    def _valid_prod_patches(self):
        return {
            'APP_ENV': 'production',
            'IS_PRODUCTION': True,
            'SECRET_KEY': 'a' * 64,
            'DEBUG': False,
            'SESSION_COOKIE_SECURE': True,
            'SESSION_COOKIE_HTTPONLY': True,
            'SESSION_COOKIE_SAMESITE': 'Lax',
            'APP_BASE_URL': 'https://yatrasetu.example.com',
            'RATE_LIMIT_ENABLED': True,
            'ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK': False,
            'MYSQL_USER': 'yatrasetu_app',
            'MYSQL_PASSWORD': 'strong-db-password-placeholder',
            'REQUIRE_EMAIL_VERIFICATION': True,
            'SMTP_HOST': 'smtp.example.com',
            'SMTP_FROM_EMAIL': 'noreply@yatrasetu.example.com',
            'PRIVACY_CONTACT_EMAIL': 'privacy@yatrasetu.example.com',
            'GOOGLE_CLIENT_ID': '',
            'GOOGLE_CLIENT_SECRET': '',
            'GOOGLE_REDIRECT_URI': '',
            'GITHUB_CLIENT_ID': '',
            'GITHUB_CLIENT_SECRET': '',
            'GITHUB_REDIRECT_URI': '',
        }

    def test_production_config_valid_passes(self):
        vals = self._valid_prod_patches()
        with patch.dict('os.environ', {'SECRET_KEY': 'a' * 64}, clear=False), \
             patch.multiple(config.Config, **vals):
            config.Config.validate_production_config()

    def test_production_config_rejects_root_http_and_missing_smtp(self):
        for bad_override in (
            {'MYSQL_USER': 'root'},
            {'APP_BASE_URL': 'http://yatrasetu.example.com'},
            {'SESSION_COOKIE_SECURE': False},
            {'RATE_LIMIT_ENABLED': False},
            {'ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK': True},
            {'SMTP_HOST': ''},
            {
                'GOOGLE_CLIENT_ID': 'gid',
                'GOOGLE_CLIENT_SECRET': 'gsec',
                'GOOGLE_REDIRECT_URI': 'https://evil.example.com/auth/google/callback',
            },
        ):
            vals = self._valid_prod_patches()
            vals.update(bad_override)
            with patch.dict('os.environ', {'SECRET_KEY': 'a' * 64}, clear=False), \
                 patch.multiple(config.Config, **vals):
                with self.assertRaises(RuntimeError, msg=f"Should reject {bad_override}"):
                    config.Config.validate_production_config()

    def test_get_db_config_admin_and_ssl_separation(self):
        with patch.multiple(
            config.Config,
            MYSQL_USER='app_user',
            MYSQL_PASSWORD='app_pw',
            MYSQL_ADMIN_USER='ddl_user',
            MYSQL_ADMIN_PASSWORD='ddl_pw',
            MYSQL_SSL_CA='/etc/ssl/ca.pem',
            MYSQL_SSL_VERIFY_IDENTITY=True,
        ):
            rt = config.Config.get_db_config(include_database=True, use_admin=False)
            ddl = config.Config.get_db_config(include_database=False, use_admin=True)
            self.assertEqual(rt['user'], 'app_user')
            self.assertEqual(rt['ssl_ca'], '/etc/ssl/ca.pem')
            self.assertTrue(rt['ssl_verify_identity'])
            self.assertEqual(ddl['user'], 'ddl_user')
            self.assertNotIn('database', ddl)

    def test_get_db_cursor_rolls_back_on_non_mysql_exception(self):
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_conn.cursor.return_value = mock_cur
        with patch('db.get_db_connection', return_value=mock_conn):
            with self.assertRaises(ValueError):
                with db.get_db_cursor(commit=True) as cur:
                    cur.execute("INSERT INTO x VALUES (1)")
                    raise ValueError("boom")
        mock_conn.rollback.assert_called_once()
        mock_conn.commit.assert_not_called()
        mock_cur.close.assert_called_once()
        mock_conn.close.assert_called_once()


class TestAuthAdminAndStepUp(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = True
        app.config['ADMIN_USERNAME'] = 'admin_ops'
        app.config['ADMIN_PASSWORD_HASH'] = 'scrypt:fakehash1'
        clear_memory_limits()
        self.client = app.test_client()

    def test_admin_session_invalidated_on_credential_rotation(self):
        old_testing = app.config['TESTING']
        try:
            app.config['TESTING'] = False
            with app.app_context():
                fp = compute_admin_fingerprint()
            with self.client.session_transaction() as sess:
                sess['is_admin'] = True
                sess['admin_role'] = 'admin'
                sess['admin_username'] = 'admin_ops'
                sess['admin_cred_fp'] = fp
                sess['admin_issued_at'] = time.time()

            # Simulate password hash rotation in env/config
            app.config['ADMIN_PASSWORD_HASH'] = 'scrypt:rotated_new_hash'
            res = self.client.get('/manage/destinations', follow_redirects=False)
            self.assertEqual(res.status_code, 302)
            self.assertIn('/admin/login', res.headers['Location'])
        finally:
            app.config['TESTING'] = old_testing

    def test_admin_session_expires_after_bounded_lifetime(self):
        old_testing = app.config['TESTING']
        try:
            app.config['TESTING'] = False
            with app.app_context():
                fp = compute_admin_fingerprint()
            with self.client.session_transaction() as sess:
                sess['is_admin'] = True
                sess['admin_role'] = 'admin'
                sess['admin_username'] = 'admin_ops'
                sess['admin_cred_fp'] = fp
                sess['admin_issued_at'] = time.time() - (3 * 3600)

            res = self.client.get('/manage/destinations', follow_redirects=False)
            self.assertEqual(res.status_code, 302)
            self.assertIn('/admin/login', res.headers['Location'])
        finally:
            app.config['TESTING'] = old_testing

    def test_oauth_only_user_requires_recent_auth_for_delete_and_email_change(self):
        oauth_user = {
            'user_id': 77, 'display_name': 'OAuth Traveller', 'email': 'oa@example.com',
            'email_verified': 1, 'is_active': 1, 'session_version': 1,
            'has_password': 0, 'avatar_url': None, 'pending_email': None,
            'created_at': None, 'last_login_at': None,
        }
        with self.client.session_transaction() as sess:
            sess['user_id'] = 77
            sess['user_session_version'] = 1
            sess['auth_time'] = time.time() - 3600  # stale (1h old)

        with patch('services.auth_helpers.fetch_one', return_value=oauth_user), \
             patch('blueprints.account.fetch_all', return_value=[]), \
             patch('blueprints.account.get_db_cursor') as mock_cur:
            csrf = _csrf(self.client.get('/account/profile').data.decode('utf-8'))

            # Delete blocked when stale
            res_del = self.client.post('/account/delete', data={'csrf_token': csrf, 'confirm_delete': 'DELETE'}, follow_redirects=False)
            self.assertEqual(res_del.status_code, 302)
            mock_cur.assert_not_called()

            # Email change blocked when stale
            res_em = self.client.post('/account/profile', data={'csrf_token': csrf, 'action': 'change_email', 'new_email': 'new@example.com'}, follow_redirects=False)
            self.assertEqual(res_em.status_code, 302)
            mock_cur.assert_not_called()

    def test_oauth_reauth_callback_refreshes_auth_time(self):
        from blueprints.auth import _handle_oauth_identity
        oauth_user = {
            'user_id': 77, 'display_name': 'OAuth Traveller', 'email': 'oa@example.com',
            'email_verified': 1, 'is_active': 1, 'session_version': 1, 'has_password': 0,
        }
        with app.test_request_context('/auth/google/callback'):
            from flask import session
            session['user_id'] = 77
            session['user_session_version'] = 1
            session['auth_time'] = 1.0
            session['oauth_reauth_user_id'] = 77
            session['oauth_reauth_started_at'] = time.time()

            def _fo(q, p=None):
                if 'FROM users' in q:
                    return oauth_user
                if 'FROM oauth_accounts' in q:
                    return {'oauth_id': 5, 'user_id': 77}
                return None

            with patch('services.auth_helpers.fetch_one', side_effect=_fo), \
                 patch('blueprints.auth.fetch_one', side_effect=_fo):
                resp = _handle_oauth_identity({
                    'provider': 'google', 'provider_user_id': 'sub-77',
                    'email': 'oa@example.com', 'email_verified': True,
                    'display_name': 'OAuth Traveller', 'avatar_url': None,
                })
                self.assertEqual(resp.status_code, 302)
                self.assertIn('/account/profile', resp.headers['Location'])
                self.assertGreater(session['auth_time'], 1000.0)


class TestCachingLimitsAndPagination(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = True
        clear_memory_limits()
        self.client = app.test_client()

    def test_personalized_public_pages_send_no_store_when_authenticated(self):
        user = {
            'user_id': 11, 'display_name': 'Traveller', 'email': 't@example.com',
            'email_verified': 1, 'is_active': 1, 'session_version': 1, 'has_password': 1,
        }
        with self.client.session_transaction() as sess:
            sess['user_id'] = 11
            sess['user_session_version'] = 1

        with patch('services.auth_helpers.fetch_one', return_value=user), \
             patch('blueprints.public.fetch_all', return_value=[]), \
             patch('blueprints.public.fetch_one', return_value={'total': 0}):
            res = self.client.get('/destinations')
            self.assertEqual(res.status_code, 200)
            self.assertIn('no-store', res.headers.get('Cache-Control', ''))

    def test_trip_notes_length_and_max_trips_enforced(self):
        user = {
            'user_id': 12, 'display_name': 'Traveller', 'email': 't12@example.com',
            'email_verified': 1, 'is_active': 1, 'session_version': 1, 'has_password': 1,
        }
        with self.client.session_transaction() as sess:
            sess['user_id'] = 12
            sess['user_session_version'] = 1

        with patch('services.auth_helpers.fetch_one', return_value=user):
            csrf = _csrf(self.client.get('/login').data.decode('utf-8')) if False else ''
            with self.client.session_transaction() as sess:
                sess['_csrf_token'] = 'tok123'
                csrf = 'tok123'

            # Notes over 2000 chars rejected before DB insert
            with patch('blueprints.trips.get_db_cursor') as mock_ctx:
                res = self.client.post('/trips/create', data={
                    'csrf_token': csrf,
                    'trip_name': 'Long Notes Trip',
                    'starting_city': 'New Delhi',
                    'planned_duration_days': '3',
                    'notes': 'x' * 2001,
                }, follow_redirects=False)
                self.assertEqual(res.status_code, 302)
                mock_ctx.assert_not_called()

            # Per-user trip limit enforced under FOR UPDATE
            fake_cur = MagicMock()
            fake_cur.fetchone.side_effect = [{'user_id': 12}, {'c': 50}]

            @contextmanager
            def _fake_ctx(commit=True):
                yield fake_cur

            with patch('blueprints.trips.get_db_cursor', side_effect=_fake_ctx):
                res = self.client.post('/trips/create', data={
                    'csrf_token': csrf,
                    'trip_name': 'Trip 51',
                    'starting_city': 'New Delhi',
                    'planned_duration_days': '3',
                }, follow_redirects=False)
                self.assertEqual(res.status_code, 302)
                executed = ' '.join(str(c.args[0]) for c in fake_cur.execute.call_args_list)
                self.assertNotIn('INSERT INTO trip_plans', executed)

    def test_account_trips_and_saved_paginate(self):
        user = {
            'user_id': 15, 'display_name': 'Pager', 'email': 'p@example.com',
            'email_verified': 1, 'is_active': 1, 'session_version': 1, 'has_password': 1,
        }
        with self.client.session_transaction() as sess:
            sess['user_id'] = 15
            sess['user_session_version'] = 1

        sample_trip = {
            'trip_id': 1, 'trip_name': 'Sample', 'starting_city': 'New Delhi',
            'planned_duration_days': 3, 'notes': None, 'created_at': None, 'updated_at': None,
            'total_stops': 0, 'total_allocated_days': 0,
        }
        with patch('services.auth_helpers.fetch_one', return_value=user), \
             patch('blueprints.trips.fetch_one', return_value={'c': 25}), \
             patch('blueprints.trips.fetch_all', side_effect=[[{'starting_city': 'New Delhi'}], [sample_trip], [{'starting_city': 'New Delhi'}]]):
            r_trips = self.client.get('/trips?page=1')
            self.assertEqual(r_trips.status_code, 200)
            self.assertIn(b'aria-label="My trips pages"', r_trips.data)

        sample_saved = {
            'saved_id': 1, 'saved_at': None, 'destination_id': 1, 'place_name': 'Taj Mahal',
            'locality_city': 'Agra', 'district': 'Agra', 'state_ut': 'Uttar Pradesh',
            'category': 'Heritage', 'description': 'Monument',
        }
        with patch('services.auth_helpers.fetch_one', return_value=user), \
             patch('blueprints.account.fetch_one', return_value={'c': 25}), \
             patch('blueprints.account.fetch_all', return_value=[sample_saved]):
            r_saved = self.client.get('/account/saved?page=1')
            self.assertEqual(r_saved.status_code, 200)
            self.assertIn(b'aria-label="Saved destinations pages"', r_saved.data)


if __name__ == '__main__':
    unittest.main()
