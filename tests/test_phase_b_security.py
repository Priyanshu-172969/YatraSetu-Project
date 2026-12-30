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


if __name__ == '__main__':
    unittest.main()
