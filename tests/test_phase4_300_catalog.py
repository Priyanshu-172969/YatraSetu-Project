"""
tests/test_phase4_300_catalog.py - Regression tests for Phase 4 (90 Hindu temples -> 300 active CSV rows),
phase-aware regional filtering/counts, mixed-collection link safety, and strict archive protection.
"""

import csv
import os
import unittest
from unittest.mock import patch

from app import app
from blueprints.public import _compute_region_counts
from import_data import PHASE_4_STATES, validate_all_datasets
from services.catalog_service import CURATED_COLLECTIONS, REGION_MAP

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
PHASE4_IDS = set(range(287, 377))
EXPECTED_P4_STATES = {
    'West Bengal': 40,
    'Odisha': 11,
    'Jharkhand': 7,
    'Bihar': 5,
    'Gujarat': 7,
    'Goa': 6,
    'Rajasthan': 4,
    'Haryana': 1,
    'Punjab': 2,
    'Assam': 5,
    'Nagaland': 1,
    'Dadra and Nagar Haveli and Daman and Diu': 1,
}


class TestPhase4CatalogAndRouting(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self._prev_gate = app.config.get('LOGIN_REQUIRED_FOR_CATALOG', True)
        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        self.client = app.test_client()
        with open(os.path.join(ROOT, 'destination_core.csv'), 'r', encoding='utf-8-sig') as f:
            self.core = list(csv.DictReader(f))
        with open(os.path.join(ROOT, 'destination_details.csv'), 'r', encoding='utf-8-sig') as f:
            self.details = list(csv.DictReader(f))

    def tearDown(self):
        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = self._prev_gate

    def test_300_record_phase4_integrity_and_hindu_scope(self):
        valid, data, errors, _ = validate_all_datasets(ROOT)
        self.assertTrue(valid, f"Validation failed: {errors}")
        self.assertEqual(len(data['core']), 300)
        self.assertEqual(len(data['details']), 300)
        self.assertEqual(len(data['budget']), 9)

        p4_rows = [r for r in self.core if r['phase'] == 'Phase 4: Miscellaneous & West Bengal']
        self.assertEqual(len(p4_rows), 90)
        self.assertEqual(sorted(int(r['serial_no']) for r in p4_rows), list(range(211, 301)))
        self.assertEqual({int(r['destination_id']) for r in p4_rows}, PHASE4_IDS)

        counts = {}
        for r in p4_rows:
            self.assertIn(r['state_ut'], PHASE_4_STATES)
            if int(r['destination_id']) == 317:
                self.assertEqual(r['category'], 'Historic Temple')
                self.assertEqual(
                    r['temple_tradition'],
                    'Shaiva worship, with the local Shakta/Bhagabati tradition documented separately',
                )
            else:
                self.assertIn('hindu', r['temple_tradition'].lower(), f"Non-Hindu tradition in Phase 4: {r}")
            counts[r['state_ut']] = counts.get(r['state_ut'], 0) + 1
        self.assertEqual(counts, EXPECTED_P4_STATES)

        # Verify key homonyms & factual corrections preserved
        by_id = {int(r['destination_id']): r for r in p4_rows}
        self.assertEqual(by_id[293]['place_name'], 'Ananta Vasudeva Temple, Bansberia')
        self.assertEqual(by_id[330]['place_name'], 'Ananta Vasudeva Temple, Bhubaneswar')
        self.assertEqual(by_id[297]['district'], 'Birbhum')  # Akalipur geographically in Birbhum
        self.assertEqual(by_id[350]['state_ut'], 'Gujarat')
        self.assertEqual(by_id[376]['state_ut'], 'Dadra and Nagar Haveli and Daman and Diu')
        self.assertEqual(by_id[362]['category'], 'Shaiva Temple')  # Tambdi Surla is Hindu Shaiva
        self.assertEqual(by_id[362]['district'], 'Kushavati')

        # Ensure zero literal markdown stars or Wikipedia URLs leaked into Phase 4 details
        det_by_id = {int(r['destination_id']): r for r in self.details}
        for did in PHASE4_IDS:
            d = det_by_id[did]
            self.assertNotIn('**', d['description'])
            self.assertNotIn('wikipedia.org', d['primary_official_source_url'].lower())
            self.assertGreater(len(d['description']), 250)

    def test_phase_aware_region_counts_prevent_cross_phase_overlap(self):
        sample = [
            {'phase': 'Phase 1: Northern India', 'state_ut': 'Rajasthan', 'c': 16},
            {'phase': 'Phase 2: Central, Maharashtra, Islands & Northeast', 'state_ut': 'Assam', 'c': 11},
            {'phase': 'Phase 4: Miscellaneous & West Bengal', 'state_ut': 'Rajasthan', 'c': 4},
            {'phase': 'Phase 4: Miscellaneous & West Bengal', 'state_ut': 'Assam', 'c': 5},
            {'phase': 'Phase 4: Miscellaneous & West Bengal', 'state_ut': 'West Bengal', 'c': 40},
        ]
        regions = {r['slug']: r for r in _compute_region_counts(sample)}
        self.assertEqual(regions['north']['dest_count'], 16)
        self.assertEqual(regions['central-northeast-islands']['dest_count'], 11)
        self.assertEqual(regions['west-bengal-misc']['dest_count'], 49)
        self.assertEqual(regions['west-bengal-misc']['state_count'], 3)

    def test_destination_list_region_filter_uses_phase_column(self):
        captured = []

        def fake_fetch_all(q, p=None):
            captured.append((q, p))
            if 'DISTINCT state_ut' in q:
                return [{'state_ut': 'West Bengal'}, {'state_ut': 'Rajasthan'}]
            if 'DISTINCT category' in q:
                return [{'category': 'Shaiva Temple'}]
            if 'DISTINCT place_name' in q:
                return [{'place_name': 'Dakshineswar Kali Temple'}]
            return []

        def fake_fetch_one(q, p=None):
            captured.append((q, p))
            return {'total': 0}

        with patch('blueprints.public.fetch_all', side_effect=fake_fetch_all), \
             patch('blueprints.public.fetch_one', side_effect=fake_fetch_one):
            res = self.client.get('/destinations?region=west-bengal-misc')

        self.assertEqual(res.status_code, 200)
        count_calls = [(q, p) for q, p in captured if 'COUNT(*)' in q]
        self.assertTrue(count_calls)
        self.assertIn('c.phase = %s', count_calls[0][0])
        self.assertIn('Phase 4: Miscellaneous & West Bengal', count_calls[0][1])

    def test_mixed_collection_hides_explore_category_link(self):
        mock_items = [
            {'serial_no': 211, 'destination_id': 287, 'place_name': 'Dakshineswar Kali Temple', 'locality_city': 'Dakshineswar', 'district': 'North 24 Parganas', 'state_ut': 'West Bengal', 'category': 'Shakta & Devi Temple', 'description': 'Desc', 'best_time_to_visit': 'Nov-Feb'},
        ]
        with patch('blueprints.public.fetch_all', return_value=mock_items):
            res_mixed = self.client.get('/collections/west-bengal-hidden-gems')
            self.assertEqual(res_mixed.status_code, 200)
            self.assertNotIn(b'Explore Category', res_mixed.data)

            res_single = self.client.get('/collections/jyotirlingas-north-deccan')
            self.assertEqual(res_single.status_code, 200)
            self.assertIn(b'Explore Category', res_single.data)


if __name__ == '__main__':
    unittest.main()
