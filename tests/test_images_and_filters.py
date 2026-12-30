"""
test_images_and_filters.py - Tests for destination photography metadata resolution,
authoritative CSV place_name mapping, license compliance, template rendering,
graceful fallbacks, and Jinja template filters (split_urls).
"""

import os
import csv
import unittest
from unittest.mock import patch
from app import app, get_destination_image, split_urls, reset_image_metadata_cache

class TestImagesAndFilters(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self._prev_gate = app.config.get('LOGIN_REQUIRED_FOR_CATALOG', True)
        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = False
        reset_image_metadata_cache()
        self.client = app.test_client()

    def tearDown(self):
        app.config['LOGIN_REQUIRED_FOR_CATALOG'] = self._prev_gate

    def test_all_50_destination_ids_map_to_authoritative_csv_and_valid_images(self):
        """
        Authoritative verification:
        Opens destination_core.csv (80 records) and verifies:
        1. Every original ID 1-50 has a verified image metadata mapping.
        2. Every mapped record (including newly fetched IDs 51-80) matches CSV place_name,
           exists on disk (> 5 KB), carries a permissible license (NO ND/NC),
           and includes artist + Wikimedia Commons source_url.
        """
        csv_path = os.path.join(app.root_path, 'destination_core.csv')
        self.assertTrue(os.path.exists(csv_path), "destination_core.csv must exist in project root")

        with open(csv_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            csv_records = list(reader)

        self.assertEqual(len(csv_records), 300, "destination_core.csv must contain exactly 300 active temple records (70 P1 + 70 P2 + 70 P3 + 90 P4)")

        pending_ids = {
            161, 188, 189, 190, 203, 205, 207, 209, 210,
            286, 289, 341, 348, 363, 367, 374, 376,
        }
        for row in csv_records:
            dest_id = int(row['destination_id'])
            expected_name = row['place_name'].strip()

            meta = get_destination_image(dest_id)
            if dest_id in pending_ids:
                # Awaits an independently verified high-res free-licensed photo (no unrelated substitutes)
                continue
            self.assertIsNotNone(
                meta,
                f"Missing image mapping for destination_id={dest_id} ('{expected_name}')"
            )

            # Strict place_name match against authoritative CSV
            self.assertEqual(
                meta['place_name'],
                expected_name,
                f"Destination ID {dest_id} mapping mismatch: expected '{expected_name}', got '{meta['place_name']}'"
            )

            # File existence and validity
            full_path = os.path.join(app.root_path, 'static', meta['path'])
            self.assertTrue(
                os.path.exists(full_path),
                f"Image file missing on disk: {full_path} for destination '{expected_name}'"
            )
            file_size = os.path.getsize(full_path)
            self.assertGreater(
                file_size,
                5000,
                f"Image file suspiciously small ({file_size} bytes): {full_path}"
            )

            # License verification: strictly NO NoDerivatives (ND) and NO NonCommercial (NC)
            import re as _re
            lic = meta.get('license', '').upper()
            self.assertIsNone(
                _re.search(r'\b(ND|NC)\b|NON-?COMMERCIAL|NO\s*DERIV', lic),
                f"Destination ID {dest_id} ('{expected_name}') has prohibited license: {meta.get('license')}"
            )

            # Provenance and attribution
            self.assertTrue(
                meta.get('artist'),
                f"Destination ID {dest_id} ('{expected_name}') must have artist attribution"
            )
            self.assertTrue(
                meta.get('source_url'),
                f"Destination ID {dest_id} ('{expected_name}') must have Wikimedia Commons source_url"
            )

    def test_get_destination_image_invalid_id(self):
        """Verifies destination image lookup returns None for invalid or non-existent IDs."""
        self.assertIsNone(get_destination_image(999))
        self.assertIsNone(get_destination_image(0))
        self.assertIsNone(get_destination_image(-5))
        self.assertIsNone(get_destination_image('invalid_string'))
        self.assertIsNone(get_destination_image(None))

    def test_homepage_and_explorer_display_images_and_fallbacks(self):
        """
        Verifies that cards display local image tags when an image exists,
        and display .card-media-fallback when an image is absent.
        """
        # Test valid retained temple (ID 15 - Kedarnath Temple)
        meta_kedar = get_destination_image(15)
        self.assertIsNotNone(meta_kedar)
        self.assertEqual(meta_kedar['filename'], '15-kedarnath-temple.jpg')

        # Mock destination list with one with image and one without
        mock_destinations = [
            {
                'destination_id': 15,
                'place_name': 'Kedarnath Temple',
                'locality_city': 'Kedarnath',
                'district': 'Rudraprayag',
                'state_ut': 'Uttarakhand',
                'category': 'Shaiva Temple',
                'description': 'High Himalayan Jyotirlinga stone temple'
            },
            {
                'destination_id': 999,
                'place_name': 'Hypothetical Unmapped Place',
                'locality_city': 'Nowhere',
                'district': 'District',
                'state_ut': 'State',
                'category': 'Temple Complex',
                'description': 'A new destination without an image file yet'
            }
        ]

        with patch('app.fetch_all', return_value=mock_destinations):
            with patch('app.fetch_one', return_value={'total': 2}):
                res = self.client.get('/destinations')
                self.assertEqual(res.status_code, 200)
                html = res.data.decode('utf-8')
                
                # Should render responsive WebP variants for ID 15 (C2)
                self.assertIn('15-kedarnath-temple-800.webp', html)
                self.assertIn('15-kedarnath-temple-400.webp', html)
                self.assertIn('alt="Kedarnath Temple"', html)
                
                # Should render fallback for ID 999
                self.assertIn('card-media-fallback', html)

    def test_detail_view_renders_hero_and_fallback(self):
        """
        Verifies that destination_detail renders hero image and attribution bar when image exists,
        and renders cleanly without hero media when image is absent.
        """
        mock_detail_with_img = {
            'destination_id': 20,
            'place_name': 'Kashi Vishwanath Temple',
            'locality_city': 'Varanasi',
            'district': 'Varanasi',
            'state_ut': 'Uttar Pradesh',
            'category': 'Shaiva Temple',
            'phase': 'Phase 1: Northern India',
            'region_group': 'Northern India',
            'temple_tradition': 'Hindu - Shaiva (Jyotirlinga)',
            'best_time_to_visit': 'Oct - Mar',
            'opening_hours_text': 'Daily',
            'entry_fee_text': 'Free general entry',
            'primary_official_source_url': 'https://shrikashivishwanath.org',
            'supporting_source_urls': 'https://uptourism.gov.in'
        }

        with patch('app.fetch_one', return_value=mock_detail_with_img):
            with patch('app.fetch_all', return_value=[]):
                res = self.client.get('/destinations/20')
                self.assertEqual(res.status_code, 200)
                html = res.data.decode('utf-8')
                self.assertIn('detail-hero-media', html)
                self.assertIn('20-kashi-vishwanath-temple.jpg', html)
                self.assertIn('detail-img-credit', html)

        # Mock destination without image (ID 999)
        mock_detail_no_img = dict(mock_detail_with_img)
        mock_detail_no_img['destination_id'] = 999
        mock_detail_no_img['place_name'] = 'Hypothetical Cave'

        with patch('app.fetch_one', return_value=mock_detail_no_img):
            with patch('app.fetch_all', return_value=[]):
                res = self.client.get('/destinations/999')
                self.assertEqual(res.status_code, 200)
                html = res.data.decode('utf-8')
                # Hero media block must not be rendered when no image exists
                self.assertNotIn('detail-hero-media', html)
                self.assertIn('Hypothetical Cave', html)

    def test_split_urls_filter(self):
        """Verifies split_urls filter handles None, empty string, single URLs, and pipe-separated lists."""
        self.assertEqual(split_urls(None), [])
        self.assertEqual(split_urls(""), [])
        self.assertEqual(split_urls("   "), [])

        single_url = "https://en.wikipedia.org/wiki/Taj_Mahal"
        self.assertEqual(split_urls(single_url), [single_url])

        multi_urls = "https://asi.nic.in/taj-mahal | https://en.wikipedia.org/wiki/Taj_Mahal"
        self.assertEqual(split_urls(multi_urls), [
            "https://asi.nic.in/taj-mahal",
            "https://en.wikipedia.org/wiki/Taj_Mahal"
        ])

        messy_urls = "  https://asi.nic.in/ | |  https://en.wikipedia.org/  | "
        self.assertEqual(split_urls(messy_urls), [
            "https://asi.nic.in/",
            "https://en.wikipedia.org/"
        ])


if __name__ == '__main__':
    unittest.main()
