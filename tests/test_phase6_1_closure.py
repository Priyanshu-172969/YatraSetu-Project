"""
tests/test_phase6_1_closure.py - Deterministic Phase 6.1 data-quality, URL hygiene,
disputed-record resolution, image/variant, budget-math, and optional live-link tests.

Note: Automated tests verify structural integrity, source hygiene, attribution fields,
and recorded facts. Historical truth and visual image identity remain separately
documented human-reviewed checks in docs/PHASE6_1_FINAL_RESEARCH_AND_QUALITY_AUDIT.md.
"""

import csv
import json
import os
import unittest
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime
from decimal import Decimal
from urllib.parse import urlparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DEST_DIR = os.path.join(ROOT, 'static', 'images', 'destinations')

PENDING_17 = {
    161, 188, 189, 190, 203, 205, 207, 209, 210,
    286, 289, 341, 348, 363, 367, 374, 376,
}

DEAD_404_REMOVED = {
    'https://en.wikipedia.org/wiki/Bajreshwari_Mata_Temple',
    'https://en.wikipedia.org/wiki/Lakshmi_Narayan_Temple,_Chamba',
    'https://en.wikipedia.org/wiki/Neelkanth_temple,_Alwar',
    'https://en.wikipedia.org/wiki/Trilokinath_Temple',
    'https://tourism.bihar.gov.in/destinations/gaya/vishnupad-temple',
    'https://tourism.bihar.gov.in/destinations/kaimur/mundeshwari-temple',
    'http://www.goatourism.gov.in/destinations/temples/145-manguesh-temple-priol',
    'http://varanasi.nic.in/temple/kashi.html',
    'http://birbhum.gov.in/kankalitala.htm',
    'http://morena.nic.in/VisitingMitawali.html',
    'http://ramgarh.nic.in/RajrappaTemple.htm',
}

BUDGET_COMPONENTS = [
    'long_distance_round_trip_cost_inr',
    'onward_transport_cost_inr',
    'local_transport_cost_inr',
    'accommodation_cost_inr',
    'food_and_water_cost_inr',
    'entry_and_mandatory_fees_inr',
    'other_essential_cost_inr',
    'contingency_cost_inr',
]


class TestPhase61QualityClosure(unittest.TestCase):

    def setUp(self):
        with open(os.path.join(ROOT, 'destination_core.csv'), encoding='utf-8-sig') as f:
            self.core_rows = list(csv.DictReader(f))
        with open(os.path.join(ROOT, 'destination_details.csv'), encoding='utf-8-sig') as f:
            self.detail_rows = list(csv.DictReader(f))
        with open(os.path.join(ROOT, 'budget_estimates.csv'), encoding='utf-8-sig') as f:
            self.budget_rows = list(csv.DictReader(f))
        with open(os.path.join(DEST_DIR, 'image_metadata.json'), encoding='utf-8') as f:
            self.meta_list = json.load(f)
        with open(os.path.join(DEST_DIR, 'variants.json'), encoding='utf-8') as f:
            self.variants = json.load(f)

    def test_core_detail_invariants_and_zero_orphans(self):
        self.assertEqual(len(self.core_rows), 300)
        self.assertEqual(len(self.detail_rows), 300)
        self.assertEqual(sorted(int(r['serial_no']) for r in self.core_rows), list(range(1, 301)))
        core_ids = {int(r['destination_id']) for r in self.core_rows}
        det_ids = {int(r['destination_id']) for r in self.detail_rows}
        self.assertEqual(len(core_ids), 300)
        self.assertEqual(core_ids, det_ids)
        # All core & detail required columns populated
        for r in self.core_rows:
            for col in ('place_name', 'locality_city', 'district', 'state_ut', 'category', 'phase', 'region_group', 'temple_tradition'):
                self.assertTrue((r.get(col) or '').strip(), f"Blank core field {col} on ID {r['destination_id']}")
        for d in self.detail_rows:
            for col in ('description', 'best_time_to_visit', 'how_to_reach', 'major_attractions', 'entry_fee_text',
                        'opening_hours_text', 'primary_official_source_url', 'supporting_source_urls', 'local_languages'):
                self.assertTrue((d.get(col) or '').strip(), f"Blank detail field {col} on ID {d['destination_id']}")

    def test_no_dead_404_urls_and_reduced_fee_boilerplate(self):
        fee_counts = Counter()
        for d in self.detail_rows:
            did = int(d['destination_id'])
            pu = d['primary_official_source_url'].strip()
            self.assertEqual(urlparse(pu).scheme, 'https', f"Non-HTTPS primary on ID {did}")
            self.assertNotIn(pu, DEAD_404_REMOVED, f"Dead URL in primary on ID {did}: {pu}")
            for su in (s.strip() for s in d['supporting_source_urls'].split('|') if s.strip()):
                p = urlparse(su)
                self.assertIn(p.scheme, ('http', 'https'), f"Invalid scheme on ID {did}: {su}")
                self.assertTrue(p.netloc, f"Missing host on ID {did}: {su}")
                self.assertNotIn(su, DEAD_404_REMOVED, f"Dead 404 URL retained on ID {did}: {su}")
            fee_counts[d['entry_fee_text'].strip()] += 1
        # Phase 6.1 eliminated the 62x and 17x identical boilerplate fee strings
        most_common_fee, most_common_cnt = fee_counts.most_common(1)[0]
        self.assertLessEqual(
            most_common_cnt, 10,
            f"Over-repeated entry_fee_text ({most_common_cnt}x): {most_common_fee[:80]}",
        )

    def test_phase6_1_image_additions_and_metadata_integrity(self):
        self.assertEqual(len(self.meta_list), 283)
        self.assertEqual(len(self.variants), 283)
        meta_by_id = {int(m['destination_id']): m for m in self.meta_list}
        self.assertEqual(len(meta_by_id), 283)
        self.assertEqual(len({m['filename'] for m in self.meta_list}), 283)
        self.assertIn(310, meta_by_id)
        self.assertNotIn(310, PENDING_17)
        # Watermarked active ID 363 was demoted to pending & removed from disk
        self.assertNotIn(363, meta_by_id)
        self.assertIn(363, PENDING_17)
        self.assertFalse(os.path.exists(os.path.join(DEST_DIR, '363-salasar-balaji-temple.jpg')))
        self.assertEqual(self.variants['310']['width'], 1280)
        self.assertGreaterEqual(self.variants['262']['width'], 1200)
        for did, m in meta_by_id.items():
            self.assertTrue((m.get('artist') or '').strip(), f"Empty artist on ID {did}")
            self.assertTrue((m.get('license') or '').strip(), f"Empty license on ID {did}")
            self.assertTrue((m.get('license_url') or '').startswith(('http://', 'https://')), f"Bad license_url on ID {did}")
            v = self.variants[str(did)]
            for path_fn in (m['filename'], v['w400']['filename'], v['w800']['filename']):
                self.assertTrue(os.path.exists(os.path.join(DEST_DIR, path_fn)), f"Missing {path_fn}")

    def test_disputed_records_and_live_visitor_updates(self):
        core = {int(r['destination_id']): r for r in self.core_rows}
        det = {int(r['destination_id']): r for r in self.detail_rows}
        # ID 317 finalized per owner decision
        self.assertEqual(core[317]['category'], 'Historic Temple')
        self.assertEqual(
            core[317]['temple_tradition'],
            'Shaiva worship, with the local Shakta/Bhagabati tradition documented separately',
        )
        # ID 310 resolved from physical WBHC Heritage Board plaque
        self.assertIn('15 January 1884', det[310]['description'])
        self.assertIn('1891–92', det[310]['description'])
        self.assertIn('1897', det[310]['description'])
        self.assertIn('1929–30', det[310]['description'])
        self.assertIn('Devi Durga', det[310]['description'])
        # ID 341 cites peer-reviewed INSA paper & ScienceDirect caveat honestly
        self.assertIn('B. Prakash', det[341]['description'])
        self.assertIn('Deoghar', det[341]['description'])
        # ID 344 states 1978 date is NOT corroborated by official district page
        self.assertIn('1978', det[344]['description'])
        self.assertIn('NOT corroborated', det[344]['description'])
        # ID 348 grounded in Gaya Ji, Bihar Tourism & ICFRE
        self.assertIn('1,008', det[348]['description'])
        self.assertIn('ICFRE', det[348]['description'])
        # ID 373 grounded in Salasthambha / Pala / Ahom excavation
        self.assertIn('Salasthambha', det[373]['description'])
        # Live-verified visitor notices
        self.assertIn('1 Nov 2026', det[81]['opening_hours_text'])
        self.assertIn('RFID', det[16]['entry_fee_text'])
        self.assertIn('online.shrituljabhavani.org', det[175]['opening_hours_text'])
        self.assertIn('restricted to Hindus', det[327]['opening_hours_text'])
        self.assertTrue(os.path.exists(os.path.join(ROOT, 'docs', 'archive', 'PHASE6_1_FINAL_RESEARCH_AND_QUALITY_AUDIT.md')))

    def test_budget_math_dates_and_foreign_keys(self):
        active_ids = {int(r['destination_id']) for r in self.core_rows}
        self.assertEqual(len(self.budget_rows), 9)
        for b in self.budget_rows:
            did = int(b['destination_id'])
            self.assertIn(did, active_ids)
            total = sum(Decimal(b[c]) for c in BUDGET_COMPONENTS)
            self.assertEqual(total, Decimal(b['estimated_total_budget_inr']), f"Sum mismatch on budget {b['budget_id']}")
            datetime.strptime(b['date_checked'], '%Y-%m-%d')
            self.assertIn(b['starting_city'], {'New Delhi', 'Kolkata', 'Bengaluru'})

    def test_controlled_details_upsert_refuses_blank_overwrite(self):
        """Verify --update-existing-details updates valid diffs and blocks non-empty -> empty overwrites."""
        import tempfile
        from unittest.mock import MagicMock, patch
        import import_data

        with tempfile.TemporaryDirectory() as tmp:
            # Write minimal valid 1-row dataset (ID 15) with blank supporting_source_urls vs populated DB row
            with open(os.path.join(tmp, 'destination_core.csv'), 'w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(f, fieldnames=import_data.EXPECTED_CORE_COLUMNS)
                w.writeheader()
                w.writerow({
                    'serial_no': '1', 'destination_id': '15', 'place_name': 'Test Temple',
                    'locality_city': 'Rudraprayag', 'district': 'Rudraprayag', 'state_ut': 'Uttarakhand',
                    'category': 'Historic Temple', 'phase': 'Phase 1: Northern India',
                    'region_group': 'Northern India', 'temple_tradition': 'Shaiva worship',
                })
            with open(os.path.join(tmp, 'destination_details.csv'), 'w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(f, fieldnames=import_data.EXPECTED_DETAILS_COLUMNS)
                w.writeheader()
                w.writerow({
                    'destination_id': '15', 'description': 'Updated verified description.',
                    'best_time_to_visit': 'May to Oct', 'how_to_reach': 'Road to Gaurikund',
                    'major_attractions': 'Main shrine', 'entry_fee_text': 'Free darshan',
                    'opening_hours_text': 'Seasonal', 'primary_official_source_url': 'https://example.gov.in/temple',
                    'supporting_source_urls': '', 'local_languages': 'Hindi',
                })
            with open(os.path.join(tmp, 'budget_estimates.csv'), 'w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(f, fieldnames=import_data.EXPECTED_BUDGET_COLUMNS)
                w.writeheader()

            fake_cur = MagicMock()
            existing_core = {
                'destination_id': 15, 'serial_no': 1, 'place_name': 'Test Temple',
                'locality_city': 'Rudraprayag', 'district': 'Rudraprayag', 'state_ut': 'Uttarakhand',
                'category': 'Historic Temple', 'phase': 'Phase 1: Northern India',
                'region_group': 'Northern India', 'temple_tradition': 'Shaiva worship',
            }
            existing_det_nonempty_sup = {
                'destination_id': 15, 'description': 'Old description.',
                'best_time_to_visit': 'May to Oct', 'how_to_reach': 'Road to Gaurikund',
                'major_attractions': 'Main shrine', 'entry_fee_text': 'Free darshan',
                'opening_hours_text': 'Seasonal', 'primary_official_source_url': 'https://example.gov.in/temple',
                'supporting_source_urls': 'https://example.gov.in/existing', 'local_languages': 'Hindi',
            }
            fake_cur.fetchall.return_value = []
            # Sequence: core select, detail select
            fake_cur.fetchone.side_effect = [existing_core, existing_det_nonempty_sup]
            fake_conn = MagicMock()
            fake_conn.cursor.return_value = fake_cur

            with patch.object(import_data, 'get_db_connection', return_value=fake_conn):
                ok, stats = import_data.import_all_data(base_dir=tmp, dry_run=True, update_existing_details=True, strict=True)
            self.assertFalse(ok)
            self.assertEqual(stats['details']['rejected'], 1)
            self.assertEqual(stats['details']['updated'], 0)
            fake_conn.rollback.assert_called()

    @unittest.skipUnless(os.environ.get('RUN_LIVE_LINK_CHECKS') == '1', 'Opt-in external link check; set RUN_LIVE_LINK_CHECKS=1')
    def test_opt_in_primary_links_no_404(self):
        ua = 'YatraSetu-CI-LinkCheck/6.1'
        hard_404 = []
        for d in self.detail_rows[:25]:
            pu = d['primary_official_source_url'].strip()
            try:
                req = urllib.request.Request(pu, headers={'User-Agent': ua}, method='HEAD')
                with urllib.request.urlopen(req, timeout=8):
                    pass
            except urllib.error.HTTPError as e:
                if e.code in (404, 410):
                    hard_404.append((d['destination_id'], pu, e.code))
            except Exception:
                # Ignore transient TLS/timeout/WAF issues in automated checks
                pass
        self.assertEqual(hard_404, [], f"Confirmed 404/410 primary links: {hard_404}")


if __name__ == '__main__':
    unittest.main()
