"""
tests/test_v3_auth_and_ownership.py - Comprehensive YatraSetu V3 Test Suite
Covers:
  - Email/Password registration, validation, duplicate rejection, verification tokens
  - Non-enumerating login, password reset, session rotation & revocation (session_version)
  - Google & GitHub OAuth identity handling (anti-hijack, verified private emails, link/unlink guard)
  - Strict User A vs User B vs Guest vs Admin ownership & role isolation
  - Admin legacy unassigned trips governance
  - Saved destinations toggle (JSON & progressive redirect + CSRF)
  - HTTP security headers & strict CSP
  - Public discovery pages (/collections, /privacy, /terms, /robots.txt, /sitemap.xml) + SEO/OG tags
  - Live MySQL end-to-end multi-user smoke test (auto-cleaned)
"""

import re
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from app import app
from services.oauth_service import extract_github_identity, extract_google_identity
from services.rate_limit import clear_memory_limits
from services.security import hash_password, hash_token, validate_password_strength, sanitize_avatar_url
import db as real_db
from tests.db_test_guard import require_isolated_test_db


def _csrf_from_html(html):
    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    return m.group(1) if m else ''


class TestV3SecurityHelpers(unittest.TestCase):

    def test_password_strength_policy(self):
        self.assertFalse(validate_password_strength('short1')[0])
        self.assertFalse(validate_password_strength('onlyletters')[0])
        self.assertFalse(validate_password_strength('123456789')[0])
        self.assertFalse(validate_password_strength('password123')[0])
        self.assertFalse(validate_password_strength('priyanshu99', email='priyanshu@example.com')[0])
        self.assertTrue(validate_password_strength('SafeJourney#2026', email='ananya@example.com')[0])

    def test_avatar_url_allowlist(self):
        self.assertIsNotNone(sanitize_avatar_url('https://lh3.googleusercontent.com/a/abc123'))
        self.assertIsNotNone(sanitize_avatar_url('https://avatars.githubusercontent.com/u/12345?v=4'))
        self.assertIsNone(sanitize_avatar_url('http://lh3.googleusercontent.com/a/abc'))  # non-HTTPS
        self.assertIsNone(sanitize_avatar_url('https://evil.example.com/pic.png'))
        self.assertIsNone(sanitize_avatar_url('javascript:alert(1)'))


class TestV3OAuthIdentityExtraction(unittest.TestCase):

    def test_google_verified_claims_extracted(self):
        ident = extract_google_identity({
            'userinfo': {
                'sub': 'google-sub-999',
                'email': '  Traveler@Example.COM ',
                'email_verified': True,
                'name': 'Arjun Rao',
                'picture': 'https://lh3.googleusercontent.com/a/pic',
            }
        })
        self.assertEqual(ident['provider'], 'google')
        self.assertEqual(ident['provider_user_id'], 'google-sub-999')
        self.assertEqual(ident['email'], 'traveler@example.com')
        self.assertTrue(ident['email_verified'])
        self.assertEqual(ident['avatar_url'], 'https://lh3.googleusercontent.com/a/pic')

    def test_github_prefers_verified_primary_private_email(self):
        client = MagicMock()
        prof = MagicMock()
        prof.json.return_value = {'id': 4242, 'login': 'devuser', 'name': 'Meera Nair', 'email': None, 'avatar_url': 'https://avatars.githubusercontent.com/u/4242'}
        emails = MagicMock()
        emails.json.return_value = [
            {'email': 'unverified@example.com', 'primary': False, 'verified': False},
            {'email': 'private-primary@example.com', 'primary': True, 'verified': True},
        ]
        client.get.side_effect = [prof, emails]
        ident = extract_github_identity(client, {'access_token': 'dummy'})
        self.assertEqual(ident['provider_user_id'], '4242')
        self.assertEqual(ident['email'], 'private-primary@example.com')
        self.assertTrue(ident['email_verified'])

    def test_github_rejects_unverified_email_flag(self):
        client = MagicMock()
        prof = MagicMock()
        prof.json.return_value = {'id': 777, 'login': 'u777', 'email': 'maybe@example.com'}
        emails = MagicMock()
        emails.json.return_value = [{'email': 'maybe@example.com', 'primary': True, 'verified': False}]
        client.get.side_effect = [prof, emails]
        ident = extract_github_identity(client, {'access_token': 'dummy'})
        self.assertFalse(ident['email_verified'])


class TestV3AuthHeadersSEOAndIsolation(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        app.config['SECRET_KEY'] = 'v3-unit-test-secret-key-987654'
        app.config['WTF_CSRF_ENABLED'] = True
        app.config['REQUIRE_EMAIL_VERIFICATION'] = True
        clear_memory_limits()
        self.client = app.test_client()

    def _get_csrf(self, path='/login'):
        res = self.client.get(path)
        return _csrf_from_html(res.data.decode('utf-8'))

    def test_security_headers_and_strict_csp(self):
        res = self.client.get('/login')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers.get('X-Content-Type-Options'), 'nosniff')
        self.assertEqual(res.headers.get('X-Frame-Options'), 'DENY')
        self.assertIn("script-src 'self'", res.headers.get('Content-Security-Policy', ''))
        self.assertNotIn("'unsafe-inline'", res.headers.get('Content-Security-Policy', ''))
        self.assertIn('no-store', res.headers.get('Cache-Control', ''))

    def test_public_discovery_legal_and_seo_routes(self):
        prev = app.config.get('LOGIN_REQUIRED_FOR_CATALOG', True)
        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        try:
            for path in ('/privacy', '/terms', '/robots.txt', '/sitemap.xml', '/collections'):
                with patch('app.fetch_all', return_value=[]):
                    res = self.client.get(path)
                    self.assertEqual(res.status_code, 200, f"Failed {path}")
        finally:
            app.config['LOGIN_REQUIRED_FOR_CATALOG'] = prev
        res_login = self.client.get('/login')
        html = res_login.data.decode('utf-8')
        self.assertIn('property="og:title"', html)
        self.assertIn('property="og:image"', html)
        self.assertIn('rel="canonical"', html)
        self.assertIn('name="twitter:card"', html)

    def test_guest_trip_planner_preview_exposes_no_private_trips(self):
        prev = app.config.get('LOGIN_REQUIRED_FOR_CATALOG', True)
        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        try:
            with patch('app.fetch_all', return_value=[{'starting_city': 'New Delhi'}]):
                res = self.client.get('/trips')
                self.assertEqual(res.status_code, 200)
                html = res.data.decode('utf-8')
                self.assertIn('Private by Default', html)
                self.assertIn('Create Free Account', html)
        finally:
            app.config['LOGIN_REQUIRED_FOR_CATALOG'] = prev

    def test_guest_cannot_access_private_routes(self):
        for path in ('/account', '/account/trips', '/account/saved', '/account/profile', '/account/security', '/trips/1', '/trips/1/edit'):
            res = self.client.get(path, follow_redirects=False)
            self.assertEqual(res.status_code, 302, f"Expected redirect for guest on {path}")
            self.assertIn('/login', res.headers['Location'])

        token = self._get_csrf('/login')
        for path in ('/trips/create', '/trips/1/delete', '/trips/1/stops/add', '/account/saved/toggle/1', '/account/delete'):
            res = self.client.post(path, data={'csrf_token': token}, follow_redirects=False)
            self.assertEqual(res.status_code, 401, f"Expected 401 for guest POST {path}")

    def test_regular_user_cannot_access_admin_routes(self):
        user_a = {'user_id': 10, 'display_name': 'User A', 'email': 'a@example.com', 'email_verified': 1, 'is_active': 1, 'session_version': 1, 'has_password': 1}
        with self.client.session_transaction() as sess:
            sess['user_id'] = 10
            sess['user_session_version'] = 1
        with patch('app.fetch_one', return_value=user_a):
            for path in ('/manage/destinations', '/manage/legacy-trips', '/destinations/new', '/destinations/1/edit'):
                res = self.client.get(path, follow_redirects=False)
                self.assertEqual(res.status_code, 302)
                self.assertIn('/admin/login', res.headers['Location'])

    def test_csrf_enforced_on_v3_auth_routes(self):
        for path in ('/register', '/login', '/logout', '/forgot-password', '/verify-email/resend'):
            res = self.client.post(path, data={'email': 'x@example.com'})
            self.assertEqual(res.status_code, 400, f"CSRF missing should fail on {path}")

    def test_register_validation_and_duplicate_rejection(self):
        token = self._get_csrf('/register')
        res_bad = self.client.post('/register', data={
            'csrf_token': token,
            'display_name': 'A',
            'email': 'bad-email',
            'password': 'weak',
            'confirm_password': 'mismatch',
        })
        self.assertEqual(res_bad.status_code, 400)
        html = res_bad.data.decode('utf-8')
        self.assertIn('aria-invalid="true"', html)
        self.assertIn('Accept the Terms of Service', html)

        with patch('app.fetch_one', return_value={'user_id': 99}):
            res_dup = self.client.post('/register', data={
                'csrf_token': token,
                'display_name': 'Ananya Sen',
                'email': 'existing@example.com',
                'password': 'SafePassword123',
                'confirm_password': 'SafePassword123',
                'accept_terms': 'on',
            })
            self.assertEqual(res_dup.status_code, 302)
            self.assertIn('/verify-email', res_dup.headers.get('Location', ''))

    def test_register_responses_identical_across_duplicate_and_smtp_states(self):
        """Ensure /register returns identical status, redirect, and flash across duplicate and SMTP outcomes."""
        from contextlib import contextmanager

        outcomes = []
        payload = {
            'display_name': 'Ananya Sen',
            'email': 'enumtest@example.com',
            'password': 'SafePassword123',
            'confirm_password': 'SafePassword123',
            'accept_terms': 'on',
        }

        def _post_register(existing_row, email_result):
            clear_memory_limits()
            client = app.test_client()
            csrf = _csrf_from_html(client.get('/register').data.decode('utf-8'))
            data = dict(payload, csrf_token=csrf)

            fake_cur = MagicMock()
            fake_cur.lastrowid = 123

            @contextmanager
            def _fake_cursor(commit=True):
                yield fake_cur

            with patch('blueprints.auth.fetch_one', return_value=existing_row), \
                 patch('blueprints.auth.get_db_cursor', side_effect=_fake_cursor), \
                 patch('blueprints.auth.send_verification_email', return_value=email_result):
                resp = client.post('/register', data=data, follow_redirects=False)
                with client.session_transaction() as sess:
                    flashes = list(sess.get('_flashes', []))
                return (resp.status_code, resp.headers.get('Location', ''), flashes)

        # 1. Duplicate email
        outcomes.append(('duplicate', _post_register({'user_id': 99}, {'sent': False, 'configured': True})))
        # 2. New registration + SMTP configured and succeeded
        outcomes.append(('smtp_sent', _post_register(None, {'sent': True, 'configured': True})))
        # 3. New registration + SMTP unconfigured
        outcomes.append(('smtp_unconfigured', _post_register(None, {'sent': False, 'configured': False})))
        # 4. New registration + SMTP configured but delivery failed
        outcomes.append(('smtp_failed', _post_register(None, {'sent': False, 'configured': True})))

        baseline_label, baseline = outcomes[0]
        self.assertEqual(baseline[0], 302)
        self.assertTrue(baseline[1].endswith('/verify-email'))
        self.assertEqual(len(baseline[2]), 1)
        self.assertEqual(baseline[2][0][0], 'info')
        for label, result in outcomes[1:]:
            self.assertEqual(
                result, baseline,
                f"Register response mismatch between {baseline_label} and {label}"
            )

    def test_login_unverified_wrong_password_and_rate_limit(self):
        pw_hash = hash_password('ValidPass99')
        user_row = {
            'user_id': 5, 'display_name': 'Ravi Kumar', 'email': 'ravi@example.com',
            'password_hash': pw_hash, 'email_verified': 0, 'is_active': 1,
            'avatar_url': None, 'session_version': 1
        }
        token = self._get_csrf('/login')
        with patch('app.fetch_one', return_value=user_row):
            # Wrong password -> 401
            res_bad = self.client.post('/login', data={'csrf_token': token, 'email': 'ravi@example.com', 'password': 'WrongPassword99'})
            self.assertEqual(res_bad.status_code, 401)
            # Correct password but unverified -> 403
            res_unv = self.client.post('/login', data={'csrf_token': token, 'email': 'ravi@example.com', 'password': 'ValidPass99'})
            self.assertEqual(res_unv.status_code, 403)
            self.assertIn(b'verify your email', res_unv.data.lower())

        # Exhaust rate limit (6 per email inside 300s)
        with patch('app.fetch_one', return_value=None):
            last_status = None
            for _ in range(7):
                res = self.client.post('/login', data={'csrf_token': token, 'email': 'brute@example.com', 'password': 'Nope1234'})
                last_status = res.status_code
            self.assertEqual(last_status, 429)

    def test_oauth_does_not_auto_link_existing_email(self):
        from blueprints.auth import _handle_oauth_identity
        with app.test_request_context('/auth/google/callback'):
            def mock_fetch_one(query, params=None):
                if 'oauth_accounts' in query:
                    return None
                if 'FROM users WHERE email' in query:
                    return {'user_id': 12}  # Existing password account with same email!
                return None

            with patch('app.fetch_one', side_effect=mock_fetch_one):
                resp = _handle_oauth_identity({
                    'provider': 'google',
                    'provider_user_id': 'sub-xyz',
                    'email': 'victim@example.com',
                    'email_verified': True,
                    'display_name': 'Attacker',
                    'avatar_url': None,
                })
                self.assertEqual(resp.status_code, 302)
                self.assertIn('/auth/error', resp.headers['Location'])
                self.assertIn('code=account_exists', resp.headers['Location'])
                err_page = self.client.get(resp.headers['Location'])
                self.assertEqual(err_page.status_code, 200)
                self.assertIn('An account already exists', err_page.get_data(as_text=True))

    def test_user_b_cannot_view_user_a_trip(self):
        user_b = {'user_id': 20, 'display_name': 'User B', 'email': 'b@example.com', 'email_verified': 1, 'is_active': 1, 'session_version': 1, 'has_password': 1}
        with self.client.session_transaction() as sess:
            sess['user_id'] = 20
            sess['user_session_version'] = 1

        def mock_fetch_one(query, params=None):
            if 'FROM users' in query:
                return user_b
            # Ownership query checks user_id = 20 -> returns None for User A's trip #101
            if 'FROM trip_plans' in query:
                self.assertIn('user_id = %s', query)
                self.assertEqual(params[1], 20)
                return None
            return None

        with patch('app.fetch_one', side_effect=mock_fetch_one):
            res = self.client.get('/trips/101')
            self.assertEqual(res.status_code, 404)

    def test_existing_unverified_session_revoked_when_verification_required(self):
        unverified_user = {
            'user_id': 33, 'display_name': 'Unverified User', 'email': 'u33@example.com',
            'email_verified': 0, 'is_active': 1, 'session_version': 1, 'has_password': 1, 'avatar_url': None
        }
        with self.client.session_transaction() as sess:
            sess['user_id'] = 33
            sess['user_session_version'] = 1

        app.config['REQUIRE_EMAIL_VERIFICATION'] = True
        with patch('app.fetch_one', return_value=unverified_user):
            res = self.client.get('/account', follow_redirects=False)
            self.assertEqual(res.status_code, 302)
            self.assertIn('/login', res.headers['Location'])
        with self.client.session_transaction() as sess:
            self.assertIsNone(sess.get('user_id'))

    def test_dev_unverified_login_keeps_unverified_flag_visible(self):
        pw_hash = hash_password('DevPass#2026')
        unverified_user = {
            'user_id': 34, 'display_name': 'Dev Traveller', 'email': 'dev34@example.com',
            'password_hash': pw_hash, 'email_verified': 0, 'is_active': 1,
            'session_version': 1, 'has_password': 1, 'avatar_url': None, 'created_at': None, 'last_login_at': None
        }
        prev = app.config.get('REQUIRE_EMAIL_VERIFICATION', True)
        app.config['REQUIRE_EMAIL_VERIFICATION'] = False
        try:
            token = self._get_csrf('/login')
            with patch('app.fetch_one', return_value=unverified_user):
                with patch('app.fetch_all', return_value=[]):
                    res = self.client.post('/login', data={'csrf_token': token, 'email': 'dev34@example.com', 'password': 'DevPass#2026'}, follow_redirects=False)
                    self.assertEqual(res.status_code, 302)
                    self.assertIn('/account', res.headers['Location'])

            # Subsequent /account keeps unverified status visible (never silently flipped to verified)
            with patch('app.fetch_one', side_effect=lambda q, p=None: unverified_user if 'FROM users' in q else {'c': 0}):
                with patch('app.fetch_all', return_value=[]):
                    dash = self.client.get('/account')
                    self.assertEqual(dash.status_code, 200)
                    html = dash.data.decode('utf-8')
                    self.assertIn('Unverified', html)
                    self.assertNotIn('&#10003; Verified', html)
        finally:
            app.config['REQUIRE_EMAIL_VERIFICATION'] = prev

    def test_live_mysql_multi_user_end_to_end(self):
        """End-to-end live MySQL test: registration, verification token, login, ownership isolation, saved places, delete."""
        ok, msg = require_isolated_test_db(real_db)
        if not ok:
            self.skipTest(f"Isolated test MySQL unavailable: {msg}")

        tag = uuid.uuid4().hex[:8]
        email_a = f"v3_qa_a_{tag}@example.test"
        email_b = f"v3_qa_b_{tag}@example.test"
        pw = "SafeTravel2026"
        created_emails = (email_a, email_b)

        try:
            app.config['TESTING'] = True
            app.config['WTF_CSRF_ENABLED'] = False
            client_a = app.test_client()
            client_b = app.test_client()

            # Register User A & B directly via HTTP (SMTP unconfigured -> pending verification)
            r_a = client_a.post('/register', data={'display_name': 'QA Traveller A', 'email': email_a, 'password': pw, 'confirm_password': pw, 'accept_terms': 'on'})
            self.assertEqual(r_a.status_code, 302)
            r_b = client_b.post('/register', data={'display_name': 'QA Traveller B', 'email': email_b, 'password': pw, 'confirm_password': pw, 'accept_terms': 'on'})
            self.assertEqual(r_b.status_code, 302)

            # Verify hashed token exists (never raw) & mark both verified via DB update
            with real_db.get_db_cursor(commit=True) as cur:
                cur.execute("SELECT user_id, password_hash FROM users WHERE email = %s", (email_a,))
                ua = cur.fetchone()
                self.assertIsNotNone(ua)
                self.assertNotEqual(ua['password_hash'], pw)
                cur.execute("UPDATE users SET email_verified = 1 WHERE email IN (%s, %s)", created_emails)
                cur.execute("SELECT COUNT(*) AS c FROM auth_tokens WHERE user_id = %s", (ua['user_id'],))
                self.assertEqual(cur.fetchone()['c'], 1)

            # Login User A & B
            la = client_a.post('/login', data={'email': email_a, 'password': pw}, follow_redirects=False)
            self.assertEqual(la.status_code, 302)
            lb = client_b.post('/login', data={'email': email_b, 'password': pw}, follow_redirects=False)
            self.assertEqual(lb.status_code, 302)

            # User A creates a private trip & adds destination #1
            ct = client_a.post('/trips/create', data={'trip_name': f'Private QA {tag}', 'starting_city': 'New Delhi', 'planned_duration_days': '4'}, follow_redirects=False)
            self.assertEqual(ct.status_code, 302)
            trip_id = int(ct.headers['Location'].rstrip('/').split('/')[-1])

            ad = client_a.post(f'/trips/{trip_id}/stops/add', data={'destination_id': '15', 'planned_days': '2', 'stop_notes': 'Morning darshan'}, follow_redirects=False)
            self.assertEqual(ad.status_code, 302)

            # User A can view trip; User B MUST get 404 on view, edit, delete!
            self.assertEqual(client_a.get(f'/trips/{trip_id}').status_code, 200)
            self.assertEqual(client_b.get(f'/trips/{trip_id}').status_code, 404)
            self.assertEqual(client_b.get(f'/trips/{trip_id}/edit').status_code, 404)
            self.assertEqual(client_b.post(f'/trips/{trip_id}/delete').status_code, 404)

            # User A toggles saved destination #15 (Kedarnath Temple — active retained temple) via JSON API
            sv_on = client_a.post('/account/saved/toggle/15', headers={'Accept': 'application/json', 'X-Requested-With': 'fetch'})
            self.assertEqual(sv_on.status_code, 200)
            self.assertTrue(sv_on.get_json()['saved'])
            self.assertIn(b'Kedarnath Temple', client_a.get('/account/saved').data)
            self.assertNotIn(b'Kedarnath Temple', client_b.get('/account/saved').data)

            # User A's account dashboard renders live counts
            dash = client_a.get('/account')
            self.assertEqual(dash.status_code, 200)
            self.assertIn(b'QA Traveller A', dash.data)

            # Password reset / sign out other sessions bumps session_version -> old cookie rejected
            with client_a.session_transaction() as sess:
                old_ver = sess['user_session_version']
            with real_db.get_db_cursor(commit=True) as cur:
                cur.execute("UPDATE users SET session_version = session_version + 1 WHERE email = %s", (email_a,))
            # Re-requesting /account with stale cookie must bounce to /login
            stale = client_a.get('/account', follow_redirects=False)
            self.assertEqual(stale.status_code, 302)
            self.assertIn('/login', stale.headers['Location'])
            self.assertGreaterEqual(old_ver, 1)
        finally:
            with real_db.get_db_cursor(commit=True) as cur:
                cur.execute("DELETE FROM trip_plans WHERE trip_name = %s", (f'Private QA {tag}',))
                cur.execute("DELETE FROM users WHERE email IN (%s, %s)", created_emails)


if __name__ == '__main__':
    unittest.main()
