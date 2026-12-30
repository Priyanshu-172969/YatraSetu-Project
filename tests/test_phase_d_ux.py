"""
tests/test_phase_d_ux.py - Regression tests for Phase D UX and accessibility fixes (D1–D12).
"""

import unittest
from unittest.mock import patch
from app import create_app


class TestPhaseDUX(unittest.TestCase):

    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        self.client = self.app.test_client()

    def test_d1_combobox_replaces_datalist_and_auto_submit(self):
        sample_dest = [{
            'serial_no': 1, 'destination_id': 15, 'place_name': 'Kedarnath Temple',
            'locality_city': 'Kedarnath', 'district': 'Rudraprayag',
            'state_ut': 'Uttarakhand', 'category': 'Shaiva Temple',
        }]
        with patch('blueprints.public.fetch_all', return_value=sample_dest), \
             patch('blueprints.public.fetch_one', return_value={'total': 1}):
            r_list = self.client.get('/destinations')
            r_bud = self.client.get('/budgets')
        self.assertEqual(r_list.status_code, 200)
        self.assertNotIn('<datalist', r_list.get_data(as_text=True))
        self.assertIn('data-combobox-options=', r_list.get_data(as_text=True))
        self.assertEqual(r_bud.status_code, 200)
        self.assertNotIn('data-auto-submit=', r_bud.get_data(as_text=True))
        self.assertIn('data-combobox="true"', r_bud.get_data(as_text=True))

        with open('static/js/main.js', encoding='utf-8') as f:
            main_js = f.read()
        self.assertNotIn('data-auto-submit', main_js)


if __name__ == '__main__':
    unittest.main()
