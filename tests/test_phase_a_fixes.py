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


if __name__ == '__main__':
    unittest.main()
