"""
tests/test_phase_f_prod.py - Regression tests for Phase F production readiness (F1–F3).
"""

import os
import unittest
from unittest.mock import patch
from werkzeug.middleware.proxy_fix import ProxyFix
from app import create_app
from db import DatabaseConnectionError


class TestPhaseFProduction(unittest.TestCase):

    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.client = self.app.test_client()

    def test_f1_healthz_ok_and_503_without_secrets(self):
        with patch('app.fetch_one', return_value={'ok': 1}):
            r_ok = self.client.get('/healthz')
        self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(r_ok.get_json(), {'status': 'ok'})

        with patch('app.fetch_one', side_effect=DatabaseConnectionError('secret-host:3306')):
            r_fail = self.client.get('/healthz')
        self.assertEqual(r_fail.status_code, 503)
        self.assertEqual(r_fail.get_json(), {'status': 'unavailable'})
        self.assertNotIn('secret-host', r_fail.get_data(as_text=True))

    def test_f1_favicon_served_200(self):
        with self.client.get('/favicon.ico') as resp:
            self.assertEqual(resp.status_code, 200)
            self.assertGreater(len(resp.data), 100)

    def test_f1_proxy_fix_enabled_only_when_trusted_proxy_count_positive(self):
        with patch.dict(os.environ, {'TRUSTED_PROXY_COUNT': '1'}):
            from config import Config
            prev = Config.TRUSTED_PROXY_COUNT
            try:
                Config.TRUSTED_PROXY_COUNT = 1
                proxied = create_app()
                self.assertIsInstance(proxied.wsgi_app, ProxyFix)
            finally:
                Config.TRUSTED_PROXY_COUNT = prev
        self.assertNotIsInstance(self.app.wsgi_app, ProxyFix)


if __name__ == '__main__':
    unittest.main()
