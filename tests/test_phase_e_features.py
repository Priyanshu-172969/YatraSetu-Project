"""
tests/test_phase_e_features.py - Regression tests for Phase E features (E1 & E4).
"""

from decimal import Decimal
import unittest
from unittest.mock import patch
from app import create_app


class TestPhaseEFeatures(unittest.TestCase):

    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.client = self.app.test_client()

    def _login_admin(self):
        with self.client.session_transaction() as sess:
            sess['is_admin'] = True
            sess['admin_username'] = 'admin'
            sess['admin_role'] = 'admin'

    def _valid_budget_payload(self, **overrides):
        data = {
            'destination_id': '15',
            'starting_city': 'New Delhi',
            'trip_duration_days': '4',
            'accommodation_nights': '3',
            'transport_mode': 'Train + Bus',
            'transport_class': '3AC',
            'target_travel_period': 'May–June',
            'long_distance_round_trip_cost_inr': '2400.50',
            'onward_transport_cost_inr': '400.00',
            'local_transport_cost_inr': '300.00',
            'accommodation_cost_inr': '1800.00',
            'food_and_water_cost_inr': '900.25',
            'entry_and_mandatory_fees_inr': '0.00',
            'other_essential_cost_inr': '250.00',
            'contingency_cost_inr': '500.00',
            # Client-tampered total MUST be ignored by server
            'estimated_total_budget_inr': '1.00',
            'calculation_methodology': 'Indicative component sum.',
            'confidence_level': 'Medium',
            'data_status': 'Indicative',
            'date_checked': '2026-12-30',
            'limitations': '',
            'source_urls': 'https://badrinath-kedarnath.gov.in/',
        }
        data.update(overrides)
        return data

    def test_e1_budget_routes_require_admin(self):
        for method, path in (
            ('get', '/manage/budgets'),
            ('get', '/manage/budgets/new'),
            ('post', '/manage/budgets/new'),
            ('post', '/manage/budgets/1/delete'),
        ):
            resp = getattr(self.client, method)(path, follow_redirects=False)
            self.assertIn(resp.status_code, (302, 401))

    def test_e1_budget_create_computes_decimal_total_server_side(self):
        self._login_admin()
        executed = []
        with patch('services.auth_helpers.is_admin_session_valid', return_value=True), \
             patch('blueprints.admin.fetch_all', return_value=[]), \
             patch('blueprints.admin.fetch_one', side_effect=[{'destination_id': 15}, None]), \
             patch('blueprints.admin.execute_query', side_effect=lambda q, p=None: executed.append((q, p))):
            resp = self.client.post('/manage/budgets/new', data=self._valid_budget_payload(), follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(executed[0][1][15], Decimal('6550.75'))

    def test_e1_budget_create_rejects_negative_cost_and_bad_nights(self):
        self._login_admin()
        with patch('services.auth_helpers.is_admin_session_valid', return_value=True), \
             patch('blueprints.admin.fetch_all', return_value=[]):
            r_neg = self.client.post('/manage/budgets/new', data=self._valid_budget_payload(contingency_cost_inr='-10'))
            self.assertEqual(r_neg.status_code, 400)
            r_nights = self.client.post('/manage/budgets/new', data=self._valid_budget_payload(accommodation_nights='9'))
            self.assertEqual(r_nights.status_code, 400)

    def test_e1_budget_delete_removes_row(self):
        self._login_admin()
        deleted = []
        with patch('services.auth_helpers.is_admin_session_valid', return_value=True), \
             patch('blueprints.admin.fetch_one', return_value={'budget_id': 5, 'starting_city': 'New Delhi', 'destination_id': 15}), \
             patch('blueprints.admin.execute_query', side_effect=lambda q, p=None: deleted.append((q, p))):
            resp = self.client.post('/manage/budgets/5/delete', follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertIn('DELETE FROM budget_estimates', deleted[0][0])


if __name__ == '__main__':
    unittest.main()
