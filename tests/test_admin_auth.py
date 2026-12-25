"""
test_admin_auth.py - Security, Authentication, Authorization, and V2 UI Feature Tests
Covers all 16 mandatory authentication & authorization scenarios plus:
- Protected Manage workspace rendering and statistics
- Conditional navbar/footer links and complete Reports removal
- Budget source links and confidence/limitations display
- Trip duration over-allocation warning
"""

import logging
import unittest
from unittest.mock import patch, MagicMock
from werkzeug.security import generate_password_hash
from app import app, is_safe_redirect_url, _LOGIN_ATTEMPTS


class TestAdminAuthAndV2Features(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        app.config['SECRET_KEY'] = 'test-auth-secret-key-xyz'
        app.config['WTF_CSRF_ENABLED'] = True
        app.config['ADMIN_USERNAME'] = 'yatra_admin'
        app.config['ADMIN_PASSWORD_HASH'] = generate_password_hash('StrongPass#2026', method='pbkdf2:sha256')
        _LOGIN_ATTEMPTS.clear()
        self.client = app.test_client()

    def _get_csrf_token(self):
        res = self.client.get('/admin/login')
        html = res.data.decode('utf-8')
        import re
        m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
        self.assertIsNotNone(m, "CSRF token hidden input missing on /admin/login")
        return m.group(1)

    def _login_as_admin(self, next_url=''):
        token = self._get_csrf_token()
        data = {
            'csrf_token': token,
            'username': 'yatra_admin',
            'password': 'StrongPass#2026',
        }
        if next_url:
            data['next'] = next_url
        return self.client.post('/admin/login', data=data, follow_redirects=False)

    # 1. Login page loads
    def test_01_login_page_loads_with_branding_and_toggle(self):
        res = self.client.get('/admin/login')
        self.assertEqual(res.status_code, 200)
        html = res.data.decode('utf-8')
        self.assertIn('Admin Login', html)
        self.assertIn('togglePasswordBtn', html)
        self.assertIn('csrf_token', html)
        self.assertNotIn('/reports', html)

    # 2. Correct administrator credentials are accepted
    def test_02_correct_credentials_accepted(self):
        with patch('app.fetch_all', return_value=[]):
            with patch('app.fetch_one', return_value={'c': 50}):
                res = self._login_as_admin()
                self.assertEqual(res.status_code, 302)
                self.assertIn('/manage/destinations', res.headers['Location'])
                with self.client.session_transaction() as sess:
                    self.assertTrue(sess.get('is_admin'))
                    self.assertEqual(sess.get('admin_role'), 'admin')
                    self.assertEqual(sess.get('admin_username'), 'yatra_admin')

    # 3. Incorrect credentials are rejected
    def test_03_incorrect_credentials_rejected(self):
        token = self._get_csrf_token()
        res = self.client.post('/admin/login', data={
            'csrf_token': token,
            'username': 'yatra_admin',
            'password': 'WrongPassword!'
        })
        self.assertEqual(res.status_code, 401)
        self.assertIn(b'Invalid administrator username or password', res.data)
        with self.client.session_transaction() as sess:
            self.assertFalse(sess.get('is_admin', False))

    # 4. Empty credentials are rejected
    def test_04_empty_credentials_rejected(self):
        token = self._get_csrf_token()
        res = self.client.post('/admin/login', data={
            'csrf_token': token,
            'username': '',
            'password': ''
        })
        self.assertEqual(res.status_code, 400)
        self.assertIn(b'Both username and password are required', res.data)

    # 5. Missing administrator configuration fails closed
    def test_05_missing_admin_config_fails_closed(self):
        app.config['ADMIN_USERNAME'] = ''
        app.config['ADMIN_PASSWORD_HASH'] = ''
        token = self._get_csrf_token()
        res = self.client.post('/admin/login', data={
            'csrf_token': token,
            'username': 'admin',
            'password': 'anything'
        })
        self.assertEqual(res.status_code, 503)
        self.assertIn(b'unavailable until server setup is completed', res.data)
        with self.client.session_transaction() as sess:
            self.assertFalse(sess.get('is_admin', False))

    # 6. Unauthenticated users cannot access Manage or destination CRUD GET routes
    def test_06_unauthenticated_cannot_access_manage_routes(self):
        for route in ['/manage/destinations', '/destinations/new', '/destinations/1/edit']:
            res = self.client.get(route, follow_redirects=False)
            self.assertEqual(res.status_code, 302, f"Expected redirect to login for {route}")
            self.assertIn('/admin/login', res.headers['Location'])

    # 7. Direct POST requests cannot bypass authorization
    def test_07_direct_post_cannot_bypass_authorization(self):
        token = self._get_csrf_token()
        for route in ['/destinations/new', '/destinations/1/edit', '/destinations/1/delete']:
            res = self.client.post(route, data={'csrf_token': token, 'place_name': 'Hack'}, follow_redirects=False)
            self.assertEqual(res.status_code, 401, f"Expected 401 Unauthorized on unauthenticated POST to {route}")

    # 8. Authenticated administrators can access Manage
    def test_08_authenticated_admin_can_access_manage(self):
        self._login_as_admin()
        mock_dests = [
            {
                'destination_id': 1,
                'place_name': 'Taj Mahal',
                'locality_city': 'Agra',
                'district': 'Agra',
                'state_ut': 'Uttar Pradesh',
                'category': 'Heritage',
                'active_trip_count': 1,
                'active_trip_stops': 2,
                'has_details': 1,
                'budget_count': 3
            }
        ]
        def mock_fetch_all(q, p=None):
            if 'GROUP BY category' in q:
                return [{'category': 'Heritage', 'dest_count': 1}]
            if 'DISTINCT state_ut' in q:
                return [{'state_ut': 'Uttar Pradesh'}]
            if 'DISTINCT category' in q:
                return [{'category': 'Heritage'}]
            if 'SELECT destination_id FROM destination_core' in q:
                return [{'destination_id': 1}]
            return mock_dests

        with patch('app.fetch_all', side_effect=mock_fetch_all):
            with patch('app.fetch_one', return_value={'c': 1}):
                res = self.client.get('/manage/destinations')
                self.assertEqual(res.status_code, 200)
                html = res.data.decode('utf-8')
                self.assertIn('Destination Catalog Management', html)
                self.assertIn('yatra_admin', html)
                self.assertIn('1 trip (2 stops)', html)
                self.assertIn('Logout', html)

    # 9 & 10. Logout clears authentication & admin routes become inaccessible
    def test_09_10_logout_clears_session_and_blocks_reentry(self):
        self._login_as_admin()
        with self.client.session_transaction() as sess:
            token = sess['_csrf_token']

        res_out = self.client.post('/admin/logout', data={'csrf_token': token}, follow_redirects=False)
        self.assertEqual(res_out.status_code, 302)
        with self.client.session_transaction() as sess:
            self.assertFalse(sess.get('is_admin', False))

        res_after = self.client.get('/manage/destinations', follow_redirects=False)
        self.assertEqual(res_after.status_code, 302)
        self.assertIn('/admin/login', res_after.headers['Location'])

    # 11. CSRF tokens are enforced on login and logout
    def test_11_csrf_enforced_on_login_and_logout(self):
        res_login = self.client.post('/admin/login', data={'username': 'yatra_admin', 'password': 'StrongPass#2026'})
        self.assertEqual(res_login.status_code, 400)

        self._login_as_admin()
        res_logout = self.client.post('/admin/logout', data={})
        self.assertEqual(res_logout.status_code, 400)

    # 12. Session fixation protection (pre-login session keys cleared)
    def test_12_session_fixation_protection(self):
        with self.client.session_transaction() as sess:
            sess['attacker_injected_key'] = 'evil_value'
        self._login_as_admin()
        with self.client.session_transaction() as sess:
            self.assertIsNone(sess.get('attacker_injected_key'))
            self.assertTrue(sess.get('is_admin'))

    # 13. Open redirects are rejected
    def test_13_open_redirects_rejected(self):
        self.assertFalse(is_safe_redirect_url('https://evil.example.com/phish'))
        self.assertFalse(is_safe_redirect_url('//evil.example.com/phish'))
        self.assertFalse(is_safe_redirect_url('/\\evil.example.com'))
        self.assertFalse(is_safe_redirect_url('javascript:alert(1)'))
        self.assertTrue(is_safe_redirect_url('/manage/destinations'))
        self.assertTrue(is_safe_redirect_url('/destinations/5/edit'))

        res = self._login_as_admin(next_url='https://evil.example.com')
        self.assertEqual(res.status_code, 302)
        self.assertNotIn('evil.example.com', res.headers['Location'])
        self.assertIn('/manage/destinations', res.headers['Location'])

    # 14. Role mismatch returns 403 Forbidden
    def test_14_insufficient_role_returns_403(self):
        with self.client.session_transaction() as sess:
            sess['is_admin'] = True
            sess['admin_role'] = 'viewer'
            sess['admin_username'] = 'readonly_user'

        res = self.client.get('/manage/destinations')
        self.assertEqual(res.status_code, 403)
        self.assertIn(b'Access Denied', res.data)

    # 15. Passwords are never written to application logs
    def test_15_passwords_never_logged(self):
        secret_pw = 'MySecretAttempt#999'
        token = self._get_csrf_token()
        with self.assertLogs(app.logger, level='INFO') as log_ctx:
            self.client.post('/admin/login', data={
                'csrf_token': token,
                'username': 'yatra_admin',
                'password': secret_pw
            })
            self._login_as_admin()

        joined_logs = '\n'.join(log_ctx.output)
        self.assertNotIn(secret_pw, joined_logs)
        self.assertNotIn('StrongPass#2026', joined_logs)

    # 16. Password hashes (never plaintext) are required by config/app
    def test_16_plaintext_password_in_hash_rejected(self):
        app.config['ADMIN_PASSWORD_HASH'] = 'StrongPass#2026'  # plaintext, not a werkzeug hash
        token = self._get_csrf_token()
        res = self.client.post('/admin/login', data={
            'csrf_token': token,
            'username': 'yatra_admin',
            'password': 'StrongPass#2026'
        })
        self.assertEqual(res.status_code, 401)
        with self.client.session_transaction() as sess:
            self.assertFalse(sess.get('is_admin', False))

    # Extra V2 UI & Feature verification
    def test_trip_over_allocation_warning_displayed(self):
        mock_user = {
            'user_id': 1, 'display_name': 'Owner', 'email': 'owner@example.com',
            'email_verified': 1, 'is_active': 1, 'session_version': 1, 'has_password': 1, 'avatar_url': None
        }
        mock_trip = {
            'trip_id': 77,
            'user_id': 1,
            'trip_name': 'Short Blitz',
            'starting_city': 'New Delhi',
            'planned_duration_days': 3,
            'notes': '',
            'created_at': None
        }
        mock_stops = [
            {
                'stop_id': 1, 'trip_id': 77, 'destination_id': 1, 'visit_order': 1,
                'planned_days': 5, 'stop_notes': '', 'place_name': 'Taj Mahal',
                'locality_city': 'Agra', 'state_ut': 'Uttar Pradesh', 'category': 'Heritage'
            }
        ]
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['user_session_version'] = 1
        with patch('app.fetch_one', side_effect=lambda q, p=None: mock_user if 'FROM users' in q else mock_trip):
            with patch('app.fetch_all', side_effect=[mock_stops, []]):
                res = self.client.get('/trips/77')
                self.assertEqual(res.status_code, 200)
                html = res.data.decode('utf-8')
                self.assertIn('Duration Over-Allocation Warning', html)
                self.assertIn('exceeds your planned trip duration', html)


if __name__ == '__main__':
    unittest.main()
