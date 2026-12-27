"""
tests/test_catalog_gate_and_landing.py - Tests for LOGIN_REQUIRED_FOR_CATALOG gate,
public landing page data minimization, /discover routing, sitemap filtering,
admin catalog pass-through, logout re-gating, and safe `next` validation.
"""

import re
import unittest
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

from app import app
from db import DatabaseConnectionError
from services.rate_limit import clear_memory_limits
from services.security import hash_password


def _csrf(html):
    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    return m.group(1) if m else ''


class TestCatalogGateAndLanding(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = True
        self._prev_gate = app.config.get('LOGIN_REQUIRED_FOR_CATALOG', True)
        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = True
        clear_memory_limits()
        self.client = app.test_client()

    def tearDown(self):
        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = self._prev_gate

    def _sample_rows(self):
        return [
            {'destination_id': i, 'place_name': f'Place {i}', 'state_ut': 'Uttar Pradesh'}
            for i in (15, 16, 20, 72, 81, 82, 83, 84, 90, 103, 108, 119, 129, 141)
        ]

    def test_every_gated_route_redirects_guest_with_exact_next(self):
        gated_paths = [
            '/discover',
            '/destinations',
            '/destinations?q=Taj',
            '/destinations/1',
            '/budgets',
            '/budgets?destination_id=1',
            '/collections',
            '/collections/golden-triangle-mughal',
            '/trips',
        ]
        for path in gated_paths:
            res = self.client.get(path, follow_redirects=False)
            self.assertEqual(res.status_code, 302, f"Expected 302 for guest on {path}")
            loc = res.headers.get('Location', '')
            parsed = urlparse(loc)
            self.assertEqual(parsed.path, '/login', f"Wrong redirect target for {path}: {loc}")
            qs = parse_qs(parsed.query)
            self.assertEqual(qs.get('next'), [path], f"Wrong next param for {path}: {qs}")
            with self.client.session_transaction() as sess:
                flashes = [m for _, m in sess.get('_flashes', [])]
            self.assertIn('Sign in to explore YatraSetu.', flashes)

    def test_public_routes_return_200_for_guest(self):
        with patch('app.check_db_connection', return_value=(True, 'ok')), \
             patch('blueprints.public.check_db_connection', return_value=(True, 'ok')), \
             patch('blueprints.public.fetch_all', return_value=self._sample_rows()):
            for path in (
                '/',
                '/login',
                '/register',
                '/verify-email',
                '/forgot-password',
                '/privacy',
                '/terms',
                '/robots.txt',
                '/sitemap.xml',
                '/admin/login',
            ):
                res = self.client.get(path)
                self.assertEqual(res.status_code, 200, f"Public route {path} failed with {res.status_code}")

    def test_landing_page_exposes_minimal_data_only_and_no_search_or_prices(self):
        with patch('blueprints.public.check_db_connection', return_value=(True, 'ok')), \
             patch('blueprints.public.fetch_all', return_value=self._sample_rows()):
            res = self.client.get('/')
            self.assertEqual(res.status_code, 200)
            html = res.data.decode('utf-8')
            self.assertIn('Create free account', html)
            self.assertIn('Log in', html)
            self.assertIn('destinationOrbit', html)
            self.assertIn('landing-preview-card', html)
            # No search box, filters, prices, or gated footer links
            self.assertNotIn('role="search"', html)
            self.assertNotIn('&#8377;', html)
            self.assertNotIn('₹', html)
            self.assertNotIn('href="/destinations"', html)
            self.assertNotIn('href="/budgets"', html)
            self.assertNotIn('href="/collections"', html)
            self.assertNotIn('href="/trips"', html)
            # Orbit cards link to register with next pointing to destination
            self.assertIn('/register?next=/destinations/', html)

    def test_sitemap_restricted_when_gate_on_and_full_when_off(self):
        res_on = self.client.get('/sitemap.xml')
        self.assertEqual(res_on.status_code, 200)
        xml_on = res_on.data.decode('utf-8')
        self.assertIn('/privacy', xml_on)
        self.assertIn('/terms', xml_on)
        self.assertNotIn('/destinations', xml_on)
        self.assertNotIn('/budgets', xml_on)
        self.assertNotIn('/collections', xml_on)

        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        with patch('blueprints.public.fetch_all', return_value=[{'destination_id': 1}]):
            res_off = self.client.get('/sitemap.xml')
            xml_off = res_off.data.decode('utf-8')
            self.assertIn('/destinations/1', xml_off)
            self.assertIn('/collections', xml_off)

    def test_signed_in_user_on_root_redirects_to_dashboard_and_logout_regating(self):
        user = {
            'user_id': 42, 'display_name': 'Asha Verma', 'email': 'asha@example.com',
            'email_verified': 1, 'is_active': 1, 'session_version': 1,
            'has_password': 1, 'avatar_url': None, 'created_at': None, 'last_login_at': None,
        }
        with self.client.session_transaction() as sess:
            sess['user_id'] = 42
            sess['user_session_version'] = 1

        with patch('services.auth_helpers.fetch_one', return_value=user):
            r_root = self.client.get('/', follow_redirects=False)
            self.assertEqual(r_root.status_code, 302)
            self.assertTrue(r_root.headers['Location'].endswith('/account/'))

            csrf = _csrf(self.client.get('/account').data.decode('utf-8')) if False else ''
            with self.client.session_transaction() as sess:
                sess['_csrf_token'] = 'tok-logout'
                csrf = 'tok-logout'
            r_out = self.client.post('/logout', data={'csrf_token': csrf}, follow_redirects=False)
            self.assertEqual(r_out.status_code, 302)

        # After logout, gated pages redirect again
        r_after = self.client.get('/destinations', follow_redirects=False)
        self.assertEqual(r_after.status_code, 302)
        parsed = urlparse(r_after.headers['Location'])
        self.assertEqual(parsed.path, '/login')
        self.assertEqual(parse_qs(parsed.query).get('next'), ['/destinations'])

    def test_admin_session_can_open_catalog_pages_without_traveller_account(self):
        with self.client.session_transaction() as sess:
            sess['is_admin'] = True
            sess['admin_role'] = 'admin'
            sess['admin_username'] = 'yatra_admin'

        mock_dest = [{'destination_id': 1, 'place_name': 'Taj Mahal', 'locality_city': 'Agra', 'district': 'Agra', 'state_ut': 'Uttar Pradesh', 'category': 'Heritage', 'description': 'Marble'}]
        with patch('blueprints.public.fetch_all', return_value=mock_dest), \
             patch('blueprints.public.fetch_one', return_value={'total': 1}):
            res = self.client.get('/destinations')
            self.assertEqual(res.status_code, 200)
            self.assertIn(b'Destination Explorer', res.data)

    def test_external_next_url_is_ignored_on_login(self):
        pw_hash = hash_password('ValidPass99')
        user = {
            'user_id': 50, 'display_name': 'Rohan Das', 'email': 'rohan@example.com',
            'password_hash': pw_hash, 'email_verified': 1, 'is_active': 1,
            'session_version': 1, 'avatar_url': None,
        }
        for bad_next in ('https://evil.example/phish', '//evil.example/phish'):
            client = app.test_client()
            csrf = _csrf(client.get('/login').data.decode('utf-8'))
            with patch('blueprints.auth.fetch_one', return_value=user):
                res = client.post('/login', data={
                    'csrf_token': csrf,
                    'email': 'rohan@example.com',
                    'password': 'ValidPass99',
                    'next': bad_next,
                }, follow_redirects=False)
                self.assertEqual(res.status_code, 302)
                self.assertNotIn('evil.example', res.headers.get('Location', ''))
                self.assertTrue(res.headers['Location'].endswith('/account/'))

    def test_flag_off_restores_public_catalog_browsing(self):
        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        with patch('blueprints.public.fetch_all', return_value=[]), \
             patch('blueprints.public.fetch_one', return_value={'total': 0}):
            res = self.client.get('/destinations')
            self.assertEqual(res.status_code, 200)

    def test_db_outage_on_gated_route_returns_503_never_grants_access(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 99
            sess['user_session_version'] = 1
        with patch('services.auth_helpers.fetch_one', side_effect=DatabaseConnectionError("DB down")):
            res = self.client.get('/destinations', follow_redirects=False)
            self.assertEqual(res.status_code, 503)


if __name__ == '__main__':
    unittest.main()
