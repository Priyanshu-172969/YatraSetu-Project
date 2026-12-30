"""
tests/test_phase6_quality_closure.py - Deterministic Phase 6 regression tests
covering all 300 records, 283 images/variants, zero empty license URLs,
source URL hygiene, and Stage D disputed-record consistency.
"""

import csv
import json
import os
import re
import unittest
from urllib.parse import urlparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DEST_DIR = os.path.join(ROOT, 'static', 'images', 'destinations')

PENDING_17 = {
    161, 188, 189, 190, 203, 205, 207, 209, 210,
    286, 289, 341, 348, 363, 367, 374, 376,
}

DEAD_REMOVED_URLS = {
    'https://asi.nic.in/Ancient_India/recent_issues/new_series_1/article_14.pdf',
    'https://sabarimala.kerala.gov.in/aranmula-parthasarathy-temple',
    'https://hooghly.gov.in/tourist-place/hanseswari-temple/',
    'https://www.asikolkata.in/24parga.aspx#JatarDeul',
    'https://taratarini.nic.in/tt/history.htm',
    'https://gaya.nic.in/tourist-place/vishnupad-temple/',
    'https://tourism.bihar.gov.in/destinations/bhagalpur/ajgaibinath-mandir',
    'https://www.shreeshamlajivishnutemple.org/about_temple.html',
}


class TestPhase6QualityClosure(unittest.TestCase):

    def setUp(self):
        with open(os.path.join(ROOT, 'destination_core.csv'), encoding='utf-8') as f:
            self.core_rows = list(csv.DictReader(f))
        with open(os.path.join(ROOT, 'destination_details.csv'), encoding='utf-8') as f:
            self.detail_rows = list(csv.DictReader(f))
        with open(os.path.join(DEST_DIR, 'image_metadata.json'), encoding='utf-8') as f:
            self.meta_list = json.load(f)
        with open(os.path.join(DEST_DIR, 'variants.json'), encoding='utf-8') as f:
            self.variants = json.load(f)

    def test_exact_300_core_and_detail_integrity(self):
        self.assertEqual(len(self.core_rows), 300)
        self.assertEqual(len(self.detail_rows), 300)
        serials = [int(r['serial_no']) for r in self.core_rows]
        ids = [int(r['destination_id']) for r in self.core_rows]
        det_ids = [int(r['destination_id']) for r in self.detail_rows]
        self.assertEqual(sorted(serials), list(range(1, 301)))
        self.assertEqual(len(set(ids)), 300)
        self.assertEqual(set(ids), set(det_ids))

    def test_image_registry_variants_and_complete_license_urls(self):
        self.assertEqual(len(self.meta_list), 283)
        self.assertEqual(len(self.variants), 283)
        seen_ids, seen_files = set(), set()
        for m in self.meta_list:
            did = int(m['destination_id'])
            self.assertNotIn(did, seen_ids)
            self.assertNotIn(m['filename'], seen_files)
            self.assertNotIn(did, PENDING_17)
            seen_ids.add(did)
            seen_files.add(m['filename'])

            # Complete non-empty permissive license + license_url
            lic = (m.get('license') or '').strip()
            lic_url = (m.get('license_url') or '').strip()
            self.assertTrue(lic, f"Missing license on ID {did}")
            self.assertTrue(lic_url.startswith(('http://', 'https://')), f"Missing/malformed license_url on ID {did}: {lic_url}")
            self.assertIsNone(re.search(r'\b(ND|NC)\b|NON-?COMMERCIAL|NO\s*DERIV', lic.upper()))

            # Valid JPEG + both WebP variants on disk
            v = self.variants.get(str(did))
            self.assertIsNotNone(v, f"Missing variants entry for ID {did}")
            self.assertTrue(os.path.exists(os.path.join(DEST_DIR, m['filename'])))
            self.assertTrue(os.path.exists(os.path.join(DEST_DIR, v['w400']['filename'])))
            self.assertTrue(os.path.exists(os.path.join(DEST_DIR, v['w800']['filename'])))

        # Phase 6 upgrades confirmed at improved resolutions
        self.assertGreaterEqual(self.variants['259']['width'], 1200)
        self.assertGreaterEqual(self.variants['290']['width'], 1200)
        self.assertGreaterEqual(self.variants['375']['height'], 1200)

    def test_source_url_hygiene_and_disputed_records(self):
        det_by_id = {int(r['destination_id']): r for r in self.detail_rows}
        core_by_id = {int(r['destination_id']): r for r in self.core_rows}

        for did, d in det_by_id.items():
            pu = (d['primary_official_source_url'] or '').strip()
            p = urlparse(pu)
            self.assertEqual(p.scheme, 'https', f"Non-HTTPS primary URL on ID {did}: {pu}")
            self.assertTrue(p.netloc, f"Malformed primary URL on ID {did}: {pu}")
            self.assertNotIn(pu, DEAD_REMOVED_URLS, f"Confirmed dead URL still in primary for ID {did}")
            self.assertNotIn('wikipedia.org', pu.lower())
            self.assertNotIn('linklist.bio', pu.lower())
            self.assertNotIn('divineguide.com', pu.lower())
            for su in (d['supporting_source_urls'] or '').split('|'):
                su = su.strip()
                if not su:
                    continue
                sp = urlparse(su)
                self.assertIn(sp.scheme, ('http', 'https'), f"Malformed supporting URL on ID {did}: {su}")
                self.assertTrue(sp.netloc)
                self.assertNotIn(su, DEAD_REMOVED_URLS)

        # Disputed record & Phase 6/6.1 report consistency
        self.assertEqual(core_by_id[317]['category'], 'Historic Temple')
        self.assertIn('Shaiva worship', core_by_id[317]['temple_tradition'])
        self.assertIn('Nil Mahadeb', det_by_id[320]['description'])
        self.assertIn('Kalika Purana', det_by_id[373]['description'])
        self.assertIn('oral', det_by_id[376]['description'].lower())
        self.assertIn('1956', det_by_id[375]['description'])
        self.assertTrue(os.path.exists(os.path.join(ROOT, 'docs', 'archive', 'PHASE6_QUALITY_CLOSURE_REPORT.md')))


if __name__ == '__main__':
    unittest.main()
