"""
tests/test_temple_heritage.py - Automated Validation for Phase 1 Northern India Temple Catalogue
"""

import csv
import json
import os
import re
import unittest
import uuid
from decimal import Decimal
from unittest.mock import patch

from app import app, get_destination_image, reset_image_metadata_cache
import db as real_db
from import_data import COST_COMPONENTS, EXPECTED_CORE_COLUMNS, reconcile_out_of_scope_destinations, validate_all_datasets
from services.catalog_service import CURATED_COLLECTIONS, REGION_MAP

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
PHASE1_WHITELIST = {15, 16, 20, 72} | set(range(81, 147))
FUTURE_PHASE_IDS = {5, 6, 7, 8, 11, 17, 18, 19, 34, 35, 50, 51, 57, 59, 60, 65, 68, 69, 71, 73, 76}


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
        with open(os.path.join(ROOT, 'data', 'future_phases', 'future_phase_core.csv'), 'r', encoding='utf-8') as f:
            self.future_core = list(csv.DictReader(f))

    def test_importer_validate_only_passes_for_70_phase1_temples(self):
        valid, data, errors, _ = validate_all_datasets(ROOT)
        self.assertTrue(valid, f"Validation errors: {errors}")
        self.assertEqual(len(data['core']), 70)
        self.assertEqual(len(data['details']), 70)
        self.assertEqual(len(data['budget']), 9)
        self.assertEqual(list(data['core'][0].keys()), EXPECTED_CORE_COLUMNS)

    def test_exact_70_phase1_whitelist_and_no_west_bengal_or_future_records(self):
        active_ids = {int(r['destination_id']) for r in self.core}
        self.assertEqual(active_ids, PHASE1_WHITELIST)
        for r in self.core:
            self.assertEqual(r['phase'], 'Phase 1: Northern India')
            self.assertEqual(r['region_group'], 'Northern India')
            self.assertNotEqual(r['state_ut'].strip().lower(), 'west bengal')
        self.assertFalse(active_ids & FUTURE_PHASE_IDS)

    def test_21_future_phase_and_55_excluded_records_archived_cleanly(self):
        fut_ids = {int(r['destination_id']) for r in self.future_core}
        self.assertEqual(fut_ids, FUTURE_PHASE_IDS)
        excl_ids = {int(r['destination_id']) for r in self.excluded}
        self.assertEqual(len(excl_ids), 55)
        active_ids = {int(r['destination_id']) for r in self.core}
        self.assertFalse(active_ids & excl_ids)

    def test_no_duplicates_and_strict_1_to_1_details(self):
        ids = [int(r['destination_id']) for r in self.core]
        names = [r['place_name'].strip().lower() for r in self.core]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(names), len(set(names)))
        det_ids = [int(r['destination_id']) for r in self.details]
        self.assertEqual(set(ids), set(det_ids))

    def test_preserved_budgets_only_for_phase1_ids_15_16_20(self):
        budget_dest_ids = {int(b['destination_id']) for b in self.budgets}
        self.assertEqual(budget_dest_ids, {15, 16, 20})
        for b in self.budgets:
            s = sum(Decimal(b[c]) for c in COST_COMPONENTS)
            self.assertEqual(s, Decimal(b['estimated_total_budget_inr']))

    def test_temple_images_unique_licensed_and_webp_present(self):
        meta_path = os.path.join(ROOT, 'static', 'images', 'destinations', 'image_metadata.json')
        variants_path = os.path.join(ROOT, 'static', 'images', 'destinations', 'variants.json')
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta = json.load(f)
        with open(variants_path, 'r', encoding='utf-8') as f:
            variants = json.load(f)

        self.assertEqual(len(meta), 69)  # 70 Phase 1 minus ID 101 pending authorized photo
        self.assertEqual(len(variants), 69)
        filenames, sources = set(), set()
        for m in meta:
            did = m['destination_id']
            self.assertIn(did, PHASE1_WHITELIST)
            self.assertNotIn(m['filename'], filenames)
            self.assertNotIn(m['source_url'], sources)
            filenames.add(m['filename'])
            sources.add(m['source_url'])
            lic = (m.get('license') or '').upper()
            self.assertIsNone(re.search(r'\b(ND|NC)\b|NON-?COMMERCIAL|NO\s*DERIV', lic), f"Prohibited license: {lic}")
            resolved = get_destination_image(did)
            self.assertIsNotNone(resolved)
            self.assertTrue(os.path.exists(os.path.join(ROOT, 'static', resolved['path'])))
            self.assertTrue(os.path.exists(os.path.join(ROOT, 'static', resolved['w400_path'])))
            self.assertTrue(os.path.exists(os.path.join(ROOT, 'static', resolved['w800_path'])))
        # ID 101 honestly returns None (graceful fallback card)
        self.assertIsNone(get_destination_image(101))

    def test_curated_collections_and_regions_phase1_consistent(self):
        for col in CURATED_COLLECTIONS:
            self.assertTrue(col['destination_ids'])
            for did in col['destination_ids']:
                self.assertIn(did, PHASE1_WHITELIST, f"Collection {col['slug']} references out-of-phase ID {did}")
        self.assertEqual(len(REGION_MAP), 4)
        self.assertIn('Phase 1: Northern India', REGION_MAP)

    def test_live_mysql_temple_catalog_integrity(self):
        ok, _ = real_db.check_db_connection()
        if not ok:
            self.skipTest("MySQL unavailable")
        self.assertEqual(real_db.fetch_one("SELECT COUNT(*) AS c FROM destination_core WHERE is_active=1")['c'], 70)
        self.assertEqual(
            real_db.fetch_one("SELECT COUNT(*) AS c FROM destination_core WHERE is_active=1 AND phase='Phase 1: Northern India'")['c'],
            70,
        )
        self.assertEqual(
            real_db.fetch_one(
                "SELECT COUNT(*) AS c FROM destination_core WHERE is_active=1 AND phase='Phase 1: Northern India' AND state_ut='West Bengal'"
            )['c'],
            0,
        )
        active_ids = [
            int(r['destination_id'])
            for r in real_db.fetch_all("SELECT destination_id FROM destination_core WHERE is_active=1")
        ]
        self.assertEqual(set(active_ids), PHASE1_WHITELIST)
        # Zero orphan details for active destinations
        orphans = real_db.fetch_one(
            "SELECT COUNT(*) AS c FROM destination_core c LEFT JOIN destination_details d ON c.destination_id=d.destination_id WHERE c.is_active=1 AND d.destination_id IS NULL"
        )['c']
        self.assertEqual(orphans, 0)
        # Only valid Phase 1 budget estimates active
        active_budgets = real_db.fetch_one(
            "SELECT COUNT(*) AS c FROM budget_estimates b INNER JOIN destination_core c ON b.destination_id=c.destination_id WHERE c.is_active=1"
        )['c']
        self.assertEqual(active_budgets, 9)

    def test_legacy_out_of_scope_deactivation_preserves_user_links(self):
        """Migration regression test: out-of-scope legacy IDs become is_active=0 while preserving trips & saved places."""
        ok, _ = real_db.check_db_connection()
        if not ok:
            self.skipTest("MySQL unavailable")

        tag = uuid.uuid4().hex[:8]
        legacy_dest_id = 999001
        test_user_email = f"legacy_mig_{tag}@example.test"
        user_id = None
        trip_id = None

        try:
            with real_db.get_db_cursor(commit=True) as cur:
                cur.execute("DELETE FROM destination_core WHERE destination_id = %s", (legacy_dest_id,))
                cur.execute("""
                    INSERT INTO destination_core (destination_id, place_name, locality_city, district, state_ut, category, is_active, phase, region_group, temple_tradition)
                    VALUES (%s, 'Legacy Synthetic Site', 'Test City', 'Test Dist', 'Odisha', 'Heritage', 1, 'Pending Regional Expansion', 'Eastern India', 'Hindu')
                """, (legacy_dest_id,))
                cur.execute("""
                    INSERT INTO destination_details (destination_id, description, best_time_to_visit, how_to_reach, major_attractions, entry_fee_text, opening_hours_text, primary_official_source_url, local_languages)
                    VALUES (%s, 'Legacy test record', 'Oct-Mar', 'Road', 'Main gate', 'Free', 'Daylight', 'https://asi.nic.in/', 'Odia')
                """, (legacy_dest_id,))
                cur.execute("""
                    INSERT INTO users (display_name, email, password_hash, email_verified, is_active, terms_accepted_at, session_version)
                    VALUES ('Legacy Tester', %s, 'scrypt:32768:8:1$dummy$dummy', 1, 1, UTC_TIMESTAMP(), 1)
                """, (test_user_email,))
                user_id = cur.lastrowid
                cur.execute("INSERT INTO saved_destinations (user_id, destination_id) VALUES (%s, %s)", (user_id, legacy_dest_id))
                cur.execute("""
                    INSERT INTO trip_plans (user_id, trip_name, starting_city, planned_duration_days)
                    VALUES (%s, 'Legacy Preservation Trip', 'New Delhi', 4)
                """, (user_id,))
                trip_id = cur.lastrowid
                cur.execute("""
                    INSERT INTO trip_plan_destinations (trip_id, destination_id, visit_order, planned_days)
                    VALUES (%s, %s, 1, 2)
                """, (trip_id, legacy_dest_id))

            # Reconcile against the 70-ID whitelist
            with real_db.get_db_cursor(commit=True) as cur:
                res = reconcile_out_of_scope_destinations(cur, PHASE1_WHITELIST)
                self.assertGreaterEqual(res['deactivated'], 1)

            row = real_db.fetch_one("SELECT is_active, place_name FROM destination_core WHERE destination_id = %s", (legacy_dest_id,))
            self.assertIsNotNone(row)
            self.assertEqual(row['is_active'], 0)
            saved_cnt = real_db.fetch_one("SELECT COUNT(*) AS c FROM saved_destinations WHERE user_id=%s AND destination_id=%s", (user_id, legacy_dest_id))['c']
            stop_cnt = real_db.fetch_one("SELECT COUNT(*) AS c FROM trip_plan_destinations WHERE trip_id=%s AND destination_id=%s", (trip_id, legacy_dest_id))['c']
            self.assertEqual(saved_cnt, 1)
            self.assertEqual(stop_cnt, 1)
        finally:
            with real_db.get_db_cursor(commit=True) as cur:
                if trip_id:
                    cur.execute("DELETE FROM trip_plan_destinations WHERE trip_id = %s", (trip_id,))
                    cur.execute("DELETE FROM trip_plans WHERE trip_id = %s", (trip_id,))
                if user_id:
                    cur.execute("DELETE FROM saved_destinations WHERE user_id = %s", (user_id,))
                    cur.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
                cur.execute("DELETE FROM destination_details WHERE destination_id = %s", (legacy_dest_id,))
                cur.execute("DELETE FROM destination_core WHERE destination_id = %s", (legacy_dest_id,))


if __name__ == '__main__':
    unittest.main()
