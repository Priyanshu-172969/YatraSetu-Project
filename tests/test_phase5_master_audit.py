"""
tests/test_phase5_master_audit.py - Regression tests for Phase 5 300-Temple Master Quality Audit
(Stage A image authenticity/metadata/variants + Stage B factual corrections, typo fixes, and source hygiene).
"""

import csv
import json
import os
import unittest

from app import get_destination_image, reset_image_metadata_cache

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


class TestPhase5MasterAudit(unittest.TestCase):

    def setUp(self):
        reset_image_metadata_cache()
        with open(os.path.join(ROOT, 'destination_core.csv'), encoding='utf-8') as f:
            self.core = {int(r['destination_id']): r for r in csv.DictReader(f)}
        with open(os.path.join(ROOT, 'destination_details.csv'), encoding='utf-8') as f:
            self.details = {int(r['destination_id']): r for r in csv.DictReader(f)}
        with open(os.path.join(ROOT, 'static', 'images', 'destinations', 'image_metadata.json'), encoding='utf-8') as f:
            self.meta = {int(m['destination_id']): m for m in json.load(f)}
        with open(os.path.join(ROOT, 'static', 'images', 'destinations', 'variants.json'), encoding='utf-8') as f:
            self.variants = json.load(f)

    def test_stage_a_283_verified_and_17_pending_integrity(self):
        self.assertEqual(len(self.core), 300)
        self.assertEqual(len(self.details), 300)
        self.assertEqual(len(self.meta), 283)
        self.assertEqual(len(self.variants), 283)
        # Confirmed wrong-temple replacements now point to verified Commons originals
        self.assertIn('Alampur_Jogulamba_Temple_Gopuram', self.meta[232]['source_url'])
        self.assertIn('Rukmini_Devi_Temple', self.meta[355]['source_url'])
        self.assertIn('Ekambareswarar5', self.meta[268]['source_url'])
        # Formerly missing 9 now resolve cleanly with both WebP variants
        for did in (101, 157, 164, 185, 208, 226, 235, 326, 344):
            img = get_destination_image(did)
            self.assertIsNotNone(img, f"Newly acquired image missing for ID {did}")
            self.assertTrue(os.path.exists(os.path.join(ROOT, 'static', img['path'])))
            self.assertTrue(os.path.exists(os.path.join(ROOT, 'static', img['w400_path'])))
            self.assertTrue(os.path.exists(os.path.join(ROOT, 'static', img['w800_path'])))
        # Nellaiappar Temple rotation fixed upright (portrait 960x1280)
        v278 = self.variants['278']
        self.assertLess(v278['width'], v278['height'])

    def test_stage_b_core_and_factual_corrections_preserved(self):
        # Typo fix synced across CSV and image_metadata.json
        self.assertEqual(self.core[321]['place_name'], 'Radha Govinda Mandir, Cheliyama')
        self.assertEqual(self.meta[321]['place_name'], 'Radha Govinda Mandir, Cheliyama')
        # Finalized Phase 6.1 classification for 317; dual naming for 320
        self.assertEqual(self.core[317]['category'], 'Historic Temple')
        self.assertIn('Shaiva worship', self.core[317]['temple_tradition'])
        self.assertIn('Shakta/Bhagabati', self.core[317]['temple_tradition'])
        self.assertIn('Nil Mahadeb', self.details[320]['description'])
        self.assertIn('Shiva Linga', self.details[320]['description'])
        # Tambdi Surla district & post-2011 Dharbandora taluka verified
        self.assertEqual(self.core[362]['district'], 'Kushavati')
        self.assertIn('Dharbandora', self.details[362]['description'])
        self.assertIn('16/29/1/2023-Rev-I/3259', self.details[362]['description'])
        # Jain classifications strictly preserved
        for jid in (107, 108, 118, 250):
            self.assertIn('Jain', self.core[jid]['temple_tradition'])
        # Zero aggregator/noisy domains leaked into primary official URLs
        bad = ('wbhealth.gov.in', 'kankaleshwari', '1temples.com', 'templespedia.com',
               'reclaimtemples.com', 'blog.templesofindia.org', 'templesinindiainfo.com',
               'wikipedia.org', 'tamilnadutemples.co.in', 'temple.yatradham.org')
        for did, d in self.details.items():
            pu = d['primary_official_source_url'].lower()
            for b in bad:
                self.assertNotIn(b, pu, f"Disallowed primary URL domain '{b}' in ID {did}: {pu}")
        # All three archived Phase 5 audit docs exist
        for fn in ('PHASE5_IMAGE_AUDIT.md', 'PHASE5_DESTINATION_DETAIL_AUDIT.md', 'PHASE5_CORRECTIONS_AND_SOURCES.md'):
            self.assertTrue(os.path.exists(os.path.join(ROOT, 'docs', 'archive', fn)), f"Missing docs/archive/{fn}")


if __name__ == '__main__':
    unittest.main()
