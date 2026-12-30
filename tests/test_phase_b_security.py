"""
tests/test_phase_b_security.py - Regression tests for Phase B security hardening (B1–B7).
"""

import time
import unittest
from unittest.mock import MagicMock, patch
from werkzeug.security import generate_password_hash
from app import create_app


class TestPhaseBSecurity(unittest.TestCase):

    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.app.config['REAUTH_MAX_AGE_SECONDS'] = 600
        self.client = self.app.test_client()
        self.user = {
            'user_id': 11, 'display_name': 'Priya', 'email': 'priya@example.com',
            'pending_email': None, 'email_verified': 1, 'is_active': 1,
            'avatar_url': None, 'session_version': 1, 'has_password': 1,
            'created_at': None, 'updated_at': None, 'last_login_at': None,
        }

    def _login_session(self, auth_time=None):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 11
            sess['user_session_version'] = 1
            if auth_time is not None:
                sess['auth_time'] = auth_time

    def test_b1_oauth_link_and_unlink_require_recent_auth(self):
        stale = time.time() - 900
        self._login_session(auth_time=stale)
        with patch('services.auth_helpers.fetch_one', return_value=self.user), \
             patch('blueprints.auth.is_google_configured', return_value=True), \
             patch('blueprints.auth.get_db_cursor') as mock_db:
            r_link = self.client.post('/auth/link/google', follow_redirects=False)
            self.assertEqual(r_link.status_code, 302)
            self.assertIn('/account/profile', r_link.headers['Location'])

            r_unlink = self.client.post('/auth/unlink/google', follow_redirects=False)
            self.assertEqual(r_unlink.status_code, 302)
            self.assertIn('/account/profile', r_unlink.headers['Location'])
            mock_db.assert_not_called()

        # Password step-up re-authentication updates auth_time
        pw_hash = generate_password_hash('CorrectPass123!')
        with patch('services.auth_helpers.fetch_one', return_value=self.user), \
             patch('blueprints.account.fetch_one', return_value={'password_hash': pw_hash}):
            r_reauth = self.client.post('/account/profile', data={'action': 'reauth_password', 'current_password': 'CorrectPass123!'})
            self.assertEqual(r_reauth.status_code, 302)
        with self.client.session_transaction() as sess:
            self.assertGreater(sess['auth_time'], time.time() - 10)

    def test_b2_current_password_checks_are_rate_limited(self):
        from services.rate_limit import _MEM_BUCKETS
        _MEM_BUCKETS.clear()
        self._login_session(auth_time=time.time())
        pw_hash = generate_password_hash('RealPass!23')
        with patch('services.auth_helpers.fetch_one', return_value=self.user), \
             patch('blueprints.account.fetch_one', return_value={'password_hash': pw_hash}), \
             patch('blueprints.account.fetch_all', return_value=[]):
            for _ in range(5):
                self.client.post('/account/security', data={
                    'action': 'change_password',
                    'current_password': 'wrong',
                    'new_password': 'NewStrongPassword123',
                    'confirm_password': 'NewStrongPassword123',
                })
            r_sec = self.client.post('/account/security', data={
                'action': 'change_password',
                'current_password': 'wrong',
                'new_password': 'NewStrongPassword123',
                'confirm_password': 'NewStrongPassword123',
            })
            self.assertEqual(r_sec.status_code, 429)

            r_email = self.client.post('/account/profile', data={
                'action': 'change_email',
                'new_email': 'newaddr@example.com',
                'current_password': 'wrong',
            })
            self.assertEqual(r_email.status_code, 429)

            r_del = self.client.post('/account/delete', data={
                'confirm_delete': 'DELETE',
                'current_password': 'wrong',
            })
            self.assertEqual(r_del.status_code, 429)

    def test_b3_email_change_revokes_sessions_and_notifies_old_address(self):
        from datetime import datetime, timedelta, timezone
        future = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(tzinfo=None)
        executed = []
        dispatched = []
        fake_cur = MagicMock()
        fake_cur.fetchone.side_effect = [
            {'token_id': 5, 'user_id': 11, 'purpose': 'email_change', 'target_email': 'new@example.com', 'expires_at': future, 'used_at': None},
            {'email': 'old@example.com', 'display_name': 'Priya'},
            None,
            {'session_version': 4},
        ]
        fake_cur.rowcount = 1
        fake_cur.execute.side_effect = lambda sql, params=None: executed.append((sql, params))
        cm = MagicMock()
        cm.__enter__.return_value = fake_cur
        cm.__exit__.return_value = False
        with patch('blueprints.auth.get_db_cursor', return_value=cm), \
             patch('blueprints.auth.send_email_async', side_effect=lambda app_obj, fn, *a, **kw: dispatched.append((fn.__name__, a))):
            resp = self.client.post('/verify-email/' + ('b' * 32))
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(any('session_version = session_version + 1' in s for s, _ in executed))
        self.assertEqual(dispatched[0][0], 'send_security_notice_email')
        self.assertEqual(dispatched[0][1][0], 'old@example.com')

    def test_b3_password_change_sends_security_notice(self):
        from services.rate_limit import _MEM_BUCKETS
        _MEM_BUCKETS.clear()
        self._login_session(auth_time=time.time())
        pw_hash = generate_password_hash('OldPass123!')
        dispatched = []
        fake_cur = MagicMock()
        fake_cur.fetchone.return_value = {'session_version': 2}
        cm = MagicMock()
        cm.__enter__.return_value = fake_cur
        cm.__exit__.return_value = False
        with patch('services.auth_helpers.fetch_one', return_value=self.user), \
             patch('blueprints.account.fetch_one', return_value={'password_hash': pw_hash}), \
             patch('blueprints.account.get_db_cursor', return_value=cm), \
             patch('blueprints.account.send_email_async', side_effect=lambda app_obj, fn, *a, **kw: dispatched.append((fn.__name__, a))):
            resp = self.client.post('/account/security', data={
                'action': 'change_password',
                'current_password': 'OldPass123!',
                'new_password': 'NewStrongPassword456!',
                'confirm_password': 'NewStrongPassword456!',
            })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(dispatched[0][0], 'send_security_notice_email')
        self.assertEqual(dispatched[0][1][0], 'priya@example.com')

    def test_b4_login_rate_limit_does_not_lock_other_ip(self):
        from services.rate_limit import _MEM_BUCKETS
        _MEM_BUCKETS.clear()
        pw_hash = generate_password_hash('ValidPass123!')
        user_row = dict(self.user, password_hash=pw_hash)
        with patch('blueprints.auth.fetch_one', return_value=user_row), \
             patch('blueprints.auth.get_db_cursor'):
            # Attacker on IP-A burns 6 wrong attempts and gets throttled
            for _ in range(6):
                r = self.client.post(
                    '/login',
                    data={'email': 'priya@example.com', 'password': 'wrong'},
                    environ_base={'REMOTE_ADDR': '198.51.100.10'},
                )
                self.assertEqual(r.status_code, 401)
            r_blocked = self.client.post(
                '/login',
                data={'email': 'priya@example.com', 'password': 'ValidPass123!'},
                environ_base={'REMOTE_ADDR': '198.51.100.10'},
            )
            self.assertEqual(r_blocked.status_code, 429)

            # Legitimate user on IP-B can still sign in cleanly
            r_victim = self.client.post(
                '/login',
                data={'email': 'priya@example.com', 'password': 'ValidPass123!'},
                environ_base={'REMOTE_ADDR': '203.0.113.25'},
            )
            self.assertEqual(r_victim.status_code, 302)

    def test_b5_oauth_error_ignores_arbitrary_reason(self):
        resp = self.client.get('/auth/error?reason=FAKE_PHISHING_BANNER&provider=evil')
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertNotIn('FAKE_PHISHING_BANNER', body)
        self.assertNotIn('evil', body.lower())
        self.assertIn('Authentication could not be completed', body)

        resp_code = self.client.get('/auth/error?code=cancelled&provider=google')
        self.assertEqual(resp_code.status_code, 200)
        self.assertIn('Google authorization was cancelled or denied', resp_code.get_data(as_text=True))

    def test_b6_admin_archive_block_does_not_leak_trip_names(self):
        with self.client.session_transaction() as sess:
            sess['is_admin'] = True
            sess['admin_username'] = 'admin'
            sess['admin_role'] = 'admin'
            sess['admin_last_active'] = time.time()
            sess['admin_session_version'] = 1
        captured_sql = []
        def fake_fetch_one(sql, params=None):
            captured_sql.append(sql)
            return {'trip_count': 2, 'stop_count': 3}
        with patch('services.auth_helpers.is_admin_session_valid', return_value=True), \
             patch('blueprints.admin.fetch_one', side_effect=fake_fetch_one):
            resp = self.client.post('/destinations/15/delete', follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(captured_sql and 'trip_name' not in captured_sql[0].lower())
        with self.client.session_transaction() as sess:
            flashes = [m for _, m in sess.get('_flashes', [])]
        joined = ' '.join(flashes)
        self.assertIn('2 trip plans', joined)
        self.assertIn('3 stops', joined)

    def test_b7_database_query_error_returns_clean_500(self):
        from db import DatabaseQueryError
        with patch('blueprints.public.check_db_connection', return_value=(True, 'ok')), \
             patch('blueprints.public.fetch_all', side_effect=DatabaseQueryError("Database error (1146): Table 'secret.tbl' missing")):
            resp = self.client.get('/')
        self.assertEqual(resp.status_code, 500)
        body = resp.get_data(as_text=True)
        self.assertIn('Server Operation Encountered an Issue', body)
        self.assertNotIn('1146', body)
        self.assertNotIn('secret.tbl', body)


if __name__ == '__main__':
    unittest.main()
