"""
test_importer_modes.py - Tests for Importer Validation, Conflict Detection,
Dry-Run / Apply modes, and Dynamic Database Initialization
"""

import csv
import os
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from import_data import (
    validate_all_datasets,
    import_all_data,
    EXPECTED_CORE_COLUMNS,
    EXPECTED_DETAILS_COLUMNS,
    EXPECTED_BUDGET_COLUMNS,
)
from init_db import parse_schema_statements, validate_db_identifier


class TestImporterAndInitDB(unittest.TestCase):

    def _write_csv(self, directory, filename, fieldnames, rows):
        path = os.path.join(directory, filename)
        with open(path, 'w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    def _sample_valid_datasets(self):
        core = [{
            'serial_no': '1', 'destination_id': '1', 'place_name': 'Test Temple', 'locality_city': 'Test City',
            'district': 'Test District', 'state_ut': 'Karnataka', 'category': 'Shaiva Temple',
            'phase': 'Phase 3: Southern India', 'region_group': 'Southern India',
            'temple_tradition': 'Hindu - Shaiva'
        }]
        details = [{
            'destination_id': '1', 'description': 'Historic monument.', 'best_time_to_visit': 'Oct-Mar',
            'how_to_reach': 'By rail and road.', 'major_attractions': 'Main hall',
            'entry_fee_text': 'Verify locally', 'opening_hours_text': 'Daylight',
            'primary_official_source_url': 'https://karnatakatourism.org/',
            'supporting_source_urls': 'https://asi.nic.in/', 'local_languages': 'Kannada, English'
        }]
        budgets = []
        for idx, city in enumerate(['New Delhi', 'Kolkata', 'Bengaluru'], start=1):
            budgets.append({
                'budget_id': str(idx), 'destination_id': '1', 'starting_city': city,
                'trip_duration_days': '3', 'accommodation_nights': '1',
                'transport_mode': 'Train', 'transport_class': 'Sleeper',
                'target_travel_period': 'Non-peak',
                'long_distance_round_trip_cost_inr': '1000', 'onward_transport_cost_inr': '200',
                'local_transport_cost_inr': '300', 'accommodation_cost_inr': '700',
                'food_and_water_cost_inr': '1200', 'entry_and_mandatory_fees_inr': '50',
                'other_essential_cost_inr': '150', 'contingency_cost_inr': '400',
                'estimated_total_budget_inr': '4000',
                'calculation_methodology': 'Indicative planning estimate.',
                'confidence_level': 'Low', 'date_checked': '2026-11-30',
                'data_status': 'Indicative', 'limitations': 'Not a live fare quotation.',
                'source_urls': 'https://www.irctc.co.in/'
            })
        return core, details, budgets

    def test_unexpected_csv_column_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            core, details, budgets = self._sample_valid_datasets()
            self._write_csv(tmp, 'destination_core.csv', EXPECTED_CORE_COLUMNS + ['extra_col'],
                            [{**core[0], 'extra_col': 'bad'}])
            self._write_csv(tmp, 'destination_details.csv', EXPECTED_DETAILS_COLUMNS, details)
            self._write_csv(tmp, 'budget_estimates.csv', EXPECTED_BUDGET_COLUMNS, budgets)

            valid, _, errors, _ = validate_all_datasets(tmp)
            self.assertFalse(valid)
            self.assertTrue(any('Unexpected extra columns' in e for e in errors))

    def test_negative_cost_and_arithmetic_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            core, details, budgets = self._sample_valid_datasets()
            budgets[0]['contingency_cost_inr'] = '-50'
            budgets[1]['estimated_total_budget_inr'] = '9999'  # mismatch
            self._write_csv(tmp, 'destination_core.csv', EXPECTED_CORE_COLUMNS, core)
            self._write_csv(tmp, 'destination_details.csv', EXPECTED_DETAILS_COLUMNS, details)
            self._write_csv(tmp, 'budget_estimates.csv', EXPECTED_BUDGET_COLUMNS, budgets)

            valid, _, errors, _ = validate_all_datasets(tmp)
            self.assertFalse(valid)
            self.assertTrue(any('Negative monetary value' in e for e in errors))
            self.assertTrue(any('Arithmetic mismatch' in e for e in errors))

    def test_incomplete_origin_city_coverage_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            core, details, budgets = self._sample_valid_datasets()
            self._write_csv(tmp, 'destination_core.csv', EXPECTED_CORE_COLUMNS, core)
            self._write_csv(tmp, 'destination_details.csv', EXPECTED_DETAILS_COLUMNS, details)
            self._write_csv(tmp, 'budget_estimates.csv', EXPECTED_BUDGET_COLUMNS, budgets[:2])  # missing Bengaluru

            valid, _, errors, _ = validate_all_datasets(tmp)
            self.assertFalse(valid)
            self.assertTrue(any('Bengaluru' in e for e in errors))

    def test_dry_run_rolls_back_and_detects_all_field_budget_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            core, details, budgets = self._sample_valid_datasets()
            self._write_csv(tmp, 'destination_core.csv', EXPECTED_CORE_COLUMNS, core)
            self._write_csv(tmp, 'destination_details.csv', EXPECTED_DETAILS_COLUMNS, details)
            self._write_csv(tmp, 'budget_estimates.csv', EXPECTED_BUDGET_COLUMNS, budgets)

            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value = mock_cursor

            # Simulate existing rows: core & details identical, New Delhi budget differs ONLY in limitations
            existing_core = dict(core[0], serial_no=1, destination_id=1)
            existing_details = dict(details[0], destination_id=1)
            existing_budget_delhi = dict(budgets[0], budget_id=1, destination_id=1,
                                         trip_duration_days=3, accommodation_nights=1,
                                         limitations='OLD DIFFERENT LIMITATIONS')

            def fetchall_side_effect():
                return []

            mock_cursor.fetchall.side_effect = fetchall_side_effect
            mock_cursor.fetchone.side_effect = [
                existing_core,
                existing_details,
                existing_budget_delhi,
                None,
                None,
            ]

            with patch('import_data.get_db_connection', return_value=mock_conn):
                success, stats = import_all_data(base_dir=tmp, dry_run=True, strict=True)

            self.assertFalse(success)
            self.assertEqual(stats['budget']['rejected'], 1)
            self.assertTrue(any('limitations' in c for c in stats['conflicts']))
            mock_conn.rollback.assert_called()
            mock_conn.commit.assert_not_called()

    def test_a1_default_import_preserves_admin_rows_and_skips_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            core, details, budgets = self._sample_valid_datasets()
            self._write_csv(tmp, 'destination_core.csv', EXPECTED_CORE_COLUMNS, core)
            self._write_csv(tmp, 'destination_details.csv', EXPECTED_DETAILS_COLUMNS, details)
            self._write_csv(tmp, 'budget_estimates.csv', EXPECTED_BUDGET_COLUMNS, budgets)

            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value = mock_cursor
            mock_cursor.fetchall.return_value = []
            # Admin edited destination_core place_name; rest should still import
            existing_core = dict(core[0], serial_no=1, destination_id=1, place_name='Admin Edited Temple')
            mock_cursor.fetchone.side_effect = [existing_core, None, None, None, None]

            with patch('import_data.get_db_connection', return_value=mock_conn), \
                 patch('import_data.reconcile_out_of_scope_destinations') as mock_rec:
                success, stats = import_all_data(base_dir=tmp, dry_run=False)

            mock_rec.assert_not_called()
            self.assertTrue(success)
            self.assertEqual(stats['core']['rejected'], 1)
            self.assertEqual(stats['details']['inserted'], 1)
            self.assertEqual(stats['budget']['inserted'], 3)
            mock_conn.commit.assert_called_once()

    def test_a1_reconcile_archives_without_deleting_details_or_budgets(self):
        from import_data import reconcile_out_of_scope_destinations
        executed_sql = []
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [{'destination_id': 999001}]
        mock_cursor.rowcount = 1
        mock_cursor.execute.side_effect = lambda sql, params=None: executed_sql.append(sql)

        res = reconcile_out_of_scope_destinations(mock_cursor, {1, 2})
        self.assertEqual(res['deactivated'], 1)
        self.assertEqual(res['details_cleaned'], 0)
        self.assertEqual(res['budgets_cleaned'], 0)
        joined = '\n'.join(executed_sql).upper()
        self.assertNotIn('DELETE FROM', joined)
        self.assertIn('SET IS_ACTIVE = 0', joined)

    def test_serial_no_duplicate_gap_and_conflict_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            core, details, budgets = self._sample_valid_datasets()
            core2 = {**core[0], 'serial_no': '3', 'destination_id': '2', 'place_name': 'Second Temple'}
            det2 = {**details[0], 'destination_id': '2'}
            self._write_csv(tmp, 'destination_core.csv', EXPECTED_CORE_COLUMNS, [core[0], core2])
            self._write_csv(tmp, 'destination_details.csv', EXPECTED_DETAILS_COLUMNS, [details[0], det2])
            self._write_csv(tmp, 'budget_estimates.csv', EXPECTED_BUDGET_COLUMNS, budgets)
            valid, _, errors, _ = validate_all_datasets(tmp)
            self.assertFalse(valid)
            self.assertTrue(any('consecutive' in e for e in errors))

            # Duplicate serial_no rejected
            core2['serial_no'] = '1'
            self._write_csv(tmp, 'destination_core.csv', EXPECTED_CORE_COLUMNS, [core[0], core2])
            valid, _, errors, _ = validate_all_datasets(tmp)
            self.assertFalse(valid)
            self.assertTrue(any('Duplicate serial_no' in e for e in errors))

    def test_init_db_ignores_hardcoded_db_selection(self):
        sql = """
        CREATE DATABASE IF NOT EXISTS yatrasetu_db;
        USE yatrasetu_db;
        CREATE TABLE IF NOT EXISTS destination_core (id INT);
        """
        stmts = parse_schema_statements(sql)
        self.assertEqual(len(stmts), 1)
        self.assertIn('CREATE TABLE IF NOT EXISTS destination_core', stmts[0])
        self.assertEqual(validate_db_identifier('custom_yatrasetu_v2'), 'custom_yatrasetu_v2')
        with self.assertRaises(ValueError):
            validate_db_identifier('bad; DROP TABLE users')


if __name__ == '__main__':
    unittest.main()
