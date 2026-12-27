"""
tests/test_temple_heritage.py - Automated Validation for Bharat Temple Heritage Transformation
"""

import csv
import json
import os
import unittest
from decimal import Decimal

from app import app, get_destination_image, reset_image_metadata_cache
import db as real_db
from import_data import COST_COMPONENTS, EXPECTED_CORE_COLUMNS, validate_all_datasets
from services.catalog_service import CURATED_COLLECTIONS

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
RETAINED_IDS = {5, 6, 7, 8, 11, 15, 16, 17, 18, 19, 20, 34, 35, 50, 51, 57, 59, 60, 65, 68, 69, 71, 72, 73, 76}


class TestTempleHeritageTransformation(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        reset_image_metadata_cache()
        self.client = app.test_client()
        with open(os.path.join(ROOT, 'destination_core.csv'), 'r', encoding='utf-8-sig') as f:
            self.core = list(csv.DictReader(f))
        with open(os.path.join(ROOT, 'destination_details.csv'), 'r', encoding='utf-8-sig') as f:
            self.details = list(csv.DictReader(f))
        with open(os.path.join(ROOT, 'budget_estimates.csv'), 'r', encoding='utf-8-sig') as f:
            self.budgets = list(csv.DictReader(f))
        with open(os.path.join(ROOT, 'data', 'excluded_destinations.csv'), 'r', encoding='utf-8') as f:
            self.excluded = list(csv.DictReader(f))

    def test_importer_validate_only_passes_for_91_temples(self):
        valid, data, errors, warnings = validate_all_datasets(ROOT)
        self.assertTrue(valid, f"Validation errors: {errors}")
        self.assertEqual(len(data['core']), 91)
        self.assertEqual(len(data['details']), 91)
        self.assertEqual(len(data['budget']), 42)
        self.assertEqual(list(data['core'][0].keys()), EXPECTED_CORE_COLUMNS)

    def test_exact_70_phase1_and_no_west_bengal_in_phase1(self):
        p1 = [r for r in self.core if r['phase'] == 'Phase 1: Northern India']
        self.assertEqual(len(p1), 70)
        wb_in_p1 = [r for r in p1 if r['state_ut'].strip().lower() == 'west bengal']
        self.assertEqual(wb_in_p1, [])
        # Bishnupur (ID 68) MUST remain in national inventory outside Phase 1
        wb_national = [r for r in self.core if int(r['destination_id']) == 68]
        self.assertEqual(len(wb_national), 1)
        self.assertNotEqual(wb_national[0]['phase'], 'Phase 1: Northern India')

    def test_all_retained_existing_temples_preserved_and_excluded_removed(self):
        active_ids = {int(r['destination_id']) for r in self.core}
        self.assertTrue(RETAINED_IDS.issubset(active_ids))
        excluded_ids = {int(r['destination_id']) for r in self.excluded}
        self.assertEqual(len(excluded_ids), 55)
        self.assertFalse(active_ids & excluded_ids, "Excluded non-temple IDs must not appear in active catalog")
        # Harmandir Sahib (10), Taj Mahal (1), Sanchi Stupa (9), Rani ki Vav (31), Key Monastery (39) excluded
        for must_exclude in (1, 2, 3, 9, 10, 31, 39, 41, 55, 67):
            self.assertNotIn(must_exclude, active_ids)

    def test_no_duplicates_and_strict_1_to_1_details(self):
        ids = [int(r['destination_id']) for r in self.core]
        names = [r['place_name'].strip().lower() for r in self.core]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(names), len(set(names)))
        det_ids = [int(r['destination_id']) for r in self.details]
        self.assertEqual(set(ids), set(det_ids))

    def test_preserved_budgets_exact_arithmetic_and_valid_fks(self):
        active_ids = {int(r['destination_id']) for r in self.core}
        for b in self.budgets:
            self.assertIn(int(b['destination_id']), active_ids)
            s = sum(Decimal(b[c]) for c in COST_COMPONENTS)
            self.assertEqual(s, Decimal(b['estimated_total_budget_inr']))

    def test_temple_images_unique_licensed_and_webp_present(self):
        meta_path = os.path.join(ROOT, 'static', 'images', 'destinations', 'image_metadata.json')
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta = json.load(f)
        self.assertEqual(len(meta), 90)  # 91 active minus 101 pending authorized photo
        import re as _re
        filenames = set()
        sources = set()
        for m in meta:
            did = m['destination_id']
            self.assertNotIn(m['filename'], filenames)
            self.assertNotIn(m['source_url'], sources)
            filenames.add(m['filename'])
            sources.add(m['source_url'])
            lic = (m.get('license') or '').upper()
            self.assertIsNone(_re.search(r'\b(ND|NC)\b|NON-?COMMERCIAL|NO\s*DERIV', lic), f"Prohibited license: {lic}")
            resolved = get_destination_image(did)
            self.assertIsNotNone(resolved)
            self.assertTrue(os.path.exists(os.path.join(ROOT, 'static', resolved['path'])))
            self.assertTrue(os.path.exists(os.path.join(ROOT, 'static', resolved['w400_path'])))
            self.assertTrue(os.path.exists(os.path.join(ROOT, 'static', resolved['w800_path'])))
        # ID 101 honestly returns None (graceful fallback card) instead of an unrelated temple photo
        self.assertIsNone(get_destination_image(101))

    def test_curated_collections_only_reference_active_temples(self):
        active_ids = {int(r['destination_id']) for r in self.core}
        for col in CURATED_COLLECTIONS:
            for did in col['destination_ids']:
                self.assertIn(did, active_ids, f"Collection {col['slug']} references inactive ID {did}")

    def test_live_mysql_temple_catalog_integrity(self):
        ok, _ = real_db.check_db_connection()
        if not ok:
            self.skipTest("MySQL unavailable")
        self.assertEqual(real_db.fetch_one("SELECT COUNT(*) AS c FROM destination_core WHERE is_active=1")['c'], 91)
        self.assertEqual(real_db.fetch_one("SELECT COUNT(*) AS c FROM destination_core WHERE is_active=0")['c'], 55)
        self.assertEqual(real_db.fetch_one("SELECT COUNT(*) AS c FROM destination_core WHERE is_active=1 AND phase='Phase 1: Northern India'")['c'], 70)
        self.assertEqual(real_db.fetch_one("SELECT COUNT(*) AS c FROM destination_core WHERE is_active=1 AND phase='Phase 1: Northern India' AND state_ut='West Bengal'")['c'], 0)
        # Orphan check
        orphans = real_db.fetch_one("SELECT COUNT(*) AS c FROM destination_core c LEFT JOIN destination_details d ON c.destination_id=d.destination_id WHERE c.is_active=1 AND d.destination_id IS NULL")['c']
        self.assertEqual(orphans, 0)


if __name__ == '__main__':
    unittest.main()
