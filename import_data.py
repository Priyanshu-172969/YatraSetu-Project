"""
import_data.py - Robust CSV Validation and Atomic Importer for YatraSetu
Safely validates and imports:
1. destination_core.csv
2. destination_details.csv
3. budget_estimates.csv

Supports:
- --validate-only : Validate CSV headers, cross-references, math, dates, and URLs without DB access
- --dry-run       : Run full validation and DB conflict/insert analysis inside a rolled-back transaction
- --apply         : Atomically apply new records while preserving existing data (default when run directly)
- --reconcile     : Explicitly archive (is_active=0, serial_no=NULL) DB destinations missing from CSV (never deletes details/budgets)
- --strict        : Abort and roll back the whole transaction if any row conflicts with existing DB values

Preserves existing records and original CSV files. Never silently overwrites conflicts.
"""

import argparse
import csv
import os
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse
from db import get_db_connection, DatabaseConnectionError

EXPECTED_CORE_COLUMNS = [
    'serial_no', 'destination_id', 'place_name', 'locality_city', 'district', 'state_ut', 'category',
    'phase', 'region_group', 'temple_tradition',
]

ALLOWED_PHASES = {
    'Phase 1: Northern India',
    'Phase 2: Central, Maharashtra, Islands & Northeast',
    'Phase 2: Central & Northeast',
    'Phase 3: Southern India',
    'Phase 4: Miscellaneous & West Bengal',
    'Pending Regional Expansion',
}

PHASE_2_STATES = {
    'Madhya Pradesh',
    'Chhattisgarh',
    'Maharashtra',
    'Andaman and Nicobar Islands',
    'Lakshadweep',
    'Arunachal Pradesh',
    'Assam',
    'Manipur',
    'Meghalaya',
    'Mizoram',
    'Nagaland',
    'Tripura',
    'Sikkim',
}

PHASE_3_STATES = {
    'Andhra Pradesh',
    'Telangana',
    'Karnataka',
    'Kerala',
    'Tamil Nadu',
    'Puducherry',
}

PHASE_4_STATES = {
    'West Bengal',
    'Odisha',
    'Jharkhand',
    'Bihar',
    'Gujarat',
    'Goa',
    'Rajasthan',
    'Haryana',
    'Punjab',
    'Assam',
    'Nagaland',
    'Dadra and Nagar Haveli and Daman and Diu',
}

EXPECTED_DETAILS_COLUMNS = [
    'destination_id', 'description', 'best_time_to_visit', 'how_to_reach',
    'major_attractions', 'entry_fee_text', 'opening_hours_text',
    'primary_official_source_url', 'supporting_source_urls', 'local_languages'
]

EXPECTED_BUDGET_COLUMNS = [
    'budget_id', 'destination_id', 'starting_city', 'trip_duration_days',
    'accommodation_nights', 'transport_mode', 'transport_class',
    'target_travel_period', 'long_distance_round_trip_cost_inr',
    'onward_transport_cost_inr', 'local_transport_cost_inr',
    'accommodation_cost_inr', 'food_and_water_cost_inr',
    'entry_and_mandatory_fees_inr', 'other_essential_cost_inr',
    'contingency_cost_inr', 'estimated_total_budget_inr',
    'calculation_methodology', 'confidence_level', 'date_checked',
    'data_status', 'limitations', 'source_urls'
]

COST_COMPONENTS = [
    'long_distance_round_trip_cost_inr',
    'onward_transport_cost_inr',
    'local_transport_cost_inr',
    'accommodation_cost_inr',
    'food_and_water_cost_inr',
    'entry_and_mandatory_fees_inr',
    'other_essential_cost_inr',
    'contingency_cost_inr'
]

EXPECTED_STARTING_CITIES = {'New Delhi', 'Kolkata', 'Bengaluru'}

ALLOWED_CATEGORIES = {
    'Shaiva Temple',
    'Vaishnava Temple',
    'Shakta & Devi Temple',
    'Sun Temple',
    'Jain Temple',
    'Buddhist Temple',
    'Rock-Cut & Cave Temple',
    'Temple Complex',
    'Historic Temple',
    'Brahma Temple',
    'Pilgrimage Shrine',
    # Legacy categories retained for backward compatibility with older snapshots/fixtures
    'Heritage',
    'Religious/Pilgrimage',
    'Cultural',
    'Wildlife',
    'Wildlife/Nature',
    'Nature/Mountain',
    'Nature/Lake',
    'Nature/Waterfall',
    'Beach/Nature',
    'Beach/Coastal',
}


def _is_valid_http_url(url_str):
    if not url_str or not isinstance(url_str, str):
        return False
    try:
        parsed = urlparse(url_str.strip())
        return parsed.scheme in ('http', 'https') and bool(parsed.netloc)
    except Exception:
        return False


def _split_multi_urls(raw_text):
    if not raw_text:
        return []
    parts = []
    for chunk in str(raw_text).replace(';', '|').split('|'):
        cleaned = chunk.strip()
        if cleaned:
            parts.append(cleaned)
    return parts


def load_and_validate_csv(filepath, expected_cols, file_label):
    """
    Reads a CSV file using utf-8-sig and performs strict header validation,
    detecting both missing and unexpected columns as well as order mismatches.
    Returns (rows, errors_list).
    """
    if not os.path.exists(filepath):
        return None, [f"File not found: {filepath}"]

    errors = []
    rows = []

    with open(filepath, mode='r', encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        header = [h.strip() for h in (reader.fieldnames or [])]

        if not header:
            return None, [f"{file_label}: Empty CSV header."]

        missing_cols = set(expected_cols) - set(header)
        unexpected_cols = set(header) - set(expected_cols)
        if missing_cols:
            errors.append(f"{file_label}: Missing required columns: {sorted(list(missing_cols))}")
        if unexpected_cols:
            errors.append(f"{file_label}: Unexpected extra columns: {sorted(list(unexpected_cols))}")
        if not missing_cols and not unexpected_cols and header != expected_cols:
            errors.append(f"{file_label}: Column order mismatch. Expected {expected_cols}, got {header}")

        if errors:
            return None, errors

        for row_idx, row in enumerate(reader, start=2):
            if None in row:
                errors.append(f"{file_label} (Row {row_idx}): Row has extra unmapped columns.")
                continue
            clean_row = {k.strip(): (v.strip() if v is not None else '') for k, v in row.items()}
            rows.append((row_idx, clean_row))

    return rows, errors


def validate_all_datasets(base_dir='.'):
    """
    Performs comprehensive pre-import validation of all three datasets.
    Returns (valid: bool, data_dict, all_errors, all_warnings).
    """
    core_path = os.path.join(base_dir, 'destination_core.csv')
    details_path = os.path.join(base_dir, 'destination_details.csv')
    budget_path = os.path.join(base_dir, 'budget_estimates.csv')

    all_errors = []
    all_warnings = []

    core_rows, core_errs = load_and_validate_csv(core_path, EXPECTED_CORE_COLUMNS, "destination_core.csv")
    details_rows, details_errs = load_and_validate_csv(details_path, EXPECTED_DETAILS_COLUMNS, "destination_details.csv")
    budget_rows, budget_errs = load_and_validate_csv(budget_path, EXPECTED_BUDGET_COLUMNS, "budget_estimates.csv")

    all_errors.extend(core_errs or [])
    all_errors.extend(details_errs or [])
    all_errors.extend(budget_errs or [])

    if all_errors:
        return False, {}, all_errors, all_warnings

    # 2. Validate destination_core
    core_ids = set()
    serial_nos_seen = set()
    place_names_seen = set()
    phase1_serials = []
    phase2_serials = []
    phase3_serials = []
    phase4_serials = []
    for row_num, row in core_rows:
        sn_str = row.get('serial_no', '')
        sn = None
        if not sn_str or not sn_str.isascii() or not sn_str.isdigit() or int(sn_str) <= 0:
            all_errors.append(f"destination_core.csv (Row {row_num}): Invalid or missing serial_no '{sn_str}'")
        else:
            sn = int(sn_str)
            if sn in serial_nos_seen:
                all_errors.append(f"destination_core.csv (Row {row_num}): Duplicate serial_no '{sn}'")
            serial_nos_seen.add(sn)

        d_id_str = row.get('destination_id')
        if not d_id_str or not d_id_str.isascii() or not d_id_str.isdigit() or int(d_id_str) <= 0:
            all_errors.append(f"destination_core.csv (Row {row_num}): Invalid or missing destination_id '{d_id_str}'")
            continue
        d_id = int(d_id_str)
        if d_id in core_ids:
            all_errors.append(f"destination_core.csv (Row {row_num}): Duplicate destination_id '{d_id}'")
        core_ids.add(d_id)

        for field in ['place_name', 'locality_city', 'district', 'state_ut', 'category', 'phase', 'region_group', 'temple_tradition']:
            if not row.get(field):
                all_errors.append(f"destination_core.csv (Row {row_num}): Missing required field '{field}'")

        phase_val = row.get('phase', '')
        if phase_val and phase_val not in ALLOWED_PHASES:
            all_errors.append(
                f"destination_core.csv (Row {row_num}): Unrecognized phase '{phase_val}'. "
                f"Allowed: {sorted(ALLOWED_PHASES)}"
            )
        state_val = row.get('state_ut', '').strip()
        if phase_val == 'Phase 1: Northern India':
            if state_val.lower() == 'west bengal':
                all_errors.append(
                    f"destination_core.csv (Row {row_num}): West Bengal must not be assigned to Phase 1: Northern India."
                )
            if sn is not None:
                phase1_serials.append(sn)
        elif phase_val == 'Phase 2: Central, Maharashtra, Islands & Northeast':
            if state_val and state_val not in PHASE_2_STATES:
                all_errors.append(
                    f"destination_core.csv (Row {row_num}): State/UT '{state_val}' is outside Phase 2 geographical scope."
                )
            if sn is not None:
                phase2_serials.append(sn)
        elif phase_val == 'Phase 3: Southern India':
            if state_val and state_val not in PHASE_3_STATES:
                all_errors.append(
                    f"destination_core.csv (Row {row_num}): State/UT '{state_val}' is outside Phase 3 geographical scope."
                )
            if sn is not None:
                phase3_serials.append(sn)
        elif phase_val == 'Phase 4: Miscellaneous & West Bengal':
            if state_val and state_val not in PHASE_4_STATES:
                all_errors.append(
                    f"destination_core.csv (Row {row_num}): State/UT '{state_val}' is outside Phase 4 geographical scope."
                )
            if sn is not None:
                phase4_serials.append(sn)

        pname_key = row.get('place_name', '').lower()
        if pname_key:
            if pname_key in place_names_seen:
                all_errors.append(f"destination_core.csv (Row {row_num}): Duplicate place_name '{row['place_name']}'")
            place_names_seen.add(pname_key)

        cat = row.get('category', '')
        if cat and cat not in ALLOWED_CATEGORIES:
            all_errors.append(
                f"destination_core.csv (Row {row_num}): Unrecognized category '{cat}'. "
                f"Allowed: {sorted(ALLOWED_CATEGORIES)}"
            )

    if core_rows and len(serial_nos_seen) == len(core_rows):
        expected_seq = list(range(1, len(core_rows) + 1))
        if sorted(serial_nos_seen) != expected_seq:
            all_errors.append(
                f"destination_core.csv: serial_no must be strictly consecutive 1..{len(core_rows)} with no gaps."
            )
    if phase1_serials and phase2_serials:
        if sorted(phase1_serials) != list(range(1, 71)):
            all_errors.append("destination_core.csv: Phase 1 serial_no range must be exactly 1..70.")
        if sorted(phase2_serials) != list(range(71, 71 + len(phase2_serials))):
            all_errors.append(
                f"destination_core.csv: Phase 2 serial_no range must be consecutive starting at 71 (expected 71..{70 + len(phase2_serials)})."
            )
    if phase2_serials and phase3_serials:
        if sorted(phase3_serials) != list(range(141, 141 + len(phase3_serials))):
            all_errors.append(
                f"destination_core.csv: Phase 3 serial_no range must be consecutive starting at 141 (expected 141..{140 + len(phase3_serials)})."
            )
    if phase3_serials and phase4_serials:
        if sorted(phase4_serials) != list(range(211, 211 + len(phase4_serials))):
            all_errors.append(
                f"destination_core.csv: Phase 4 serial_no range must be consecutive starting at 211 (expected 211..{210 + len(phase4_serials)})."
            )

    # 3. Validate destination_details
    details_ids = set()
    for row_num, row in details_rows:
        d_id_str = row.get('destination_id')
        if not d_id_str or not d_id_str.isdigit() or int(d_id_str) <= 0:
            all_errors.append(f"destination_details.csv (Row {row_num}): Invalid destination_id '{d_id_str}'")
            continue
        d_id = int(d_id_str)
        if d_id in details_ids:
            all_errors.append(f"destination_details.csv (Row {row_num}): Duplicate destination_id '{d_id}'")
        details_ids.add(d_id)

        if d_id not in core_ids:
            all_errors.append(
                f"destination_details.csv (Row {row_num}): References destination_id {d_id} not found in destination_core.csv"
            )

        required_detail_fields = [
            'description', 'best_time_to_visit', 'how_to_reach', 'major_attractions',
            'entry_fee_text', 'opening_hours_text', 'primary_official_source_url', 'local_languages'
        ]
        for field in required_detail_fields:
            if not row.get(field):
                all_errors.append(f"destination_details.csv (Row {row_num}): Missing required field '{field}'")

        primary_url = row.get('primary_official_source_url', '')
        if primary_url and not _is_valid_http_url(primary_url):
            all_errors.append(
                f"destination_details.csv (Row {row_num}): Invalid primary_official_source_url '{primary_url}'"
            )

        for sup_url in _split_multi_urls(row.get('supporting_source_urls', '')):
            if not _is_valid_http_url(sup_url):
                all_errors.append(
                    f"destination_details.csv (Row {row_num}): Invalid supporting_source_urls entry '{sup_url}'"
                )

    missing_details = core_ids - details_ids
    if missing_details:
        all_errors.append(
            f"destination_details.csv: Missing 1:1 detail records for destination_id(s): {sorted(missing_details)}"
        )

    # 4. Validate budget_estimates
    budget_ids = set()
    dest_city_pairs = set()
    dest_cities_map = {d_id: set() for d_id in core_ids}

    required_budget_text = [
        'transport_mode', 'transport_class', 'target_travel_period',
        'calculation_methodology', 'confidence_level', 'data_status',
        'limitations', 'source_urls'
    ]

    for row_num, row in budget_rows:
        b_id_str = row.get('budget_id')
        if not b_id_str or not b_id_str.isdigit() or int(b_id_str) <= 0:
            all_errors.append(f"budget_estimates.csv (Row {row_num}): Invalid budget_id '{b_id_str}'")
            continue
        b_id = int(b_id_str)
        if b_id in budget_ids:
            all_errors.append(f"budget_estimates.csv (Row {row_num}): Duplicate budget_id '{b_id}'")
        budget_ids.add(b_id)

        d_id_str = row.get('destination_id')
        if not d_id_str or not d_id_str.isdigit() or int(d_id_str) <= 0:
            all_errors.append(f"budget_estimates.csv (Row {row_num}): Invalid destination_id '{d_id_str}'")
            continue
        d_id = int(d_id_str)

        if d_id not in core_ids:
            all_errors.append(
                f"budget_estimates.csv (Row {row_num}): References destination_id {d_id} not found in destination_core.csv"
            )

        city = row.get('starting_city')
        if not city:
            all_errors.append(f"budget_estimates.csv (Row {row_num}): Missing starting_city")
        else:
            if city not in EXPECTED_STARTING_CITIES:
                all_errors.append(
                    f"budget_estimates.csv (Row {row_num}): Unexpected starting_city '{city}'. "
                    f"Expected one of {sorted(EXPECTED_STARTING_CITIES)}"
                )
            pair = (d_id, city)
            if pair in dest_city_pairs:
                all_errors.append(
                    f"budget_estimates.csv (Row {row_num}): Duplicate (destination_id, starting_city) pair: {pair}"
                )
            dest_city_pairs.add(pair)
            if d_id in dest_cities_map:
                dest_cities_map[d_id].add(city)

        # Validate duration & accommodation nights
        dur_str = row.get('trip_duration_days', '')
        nights_str = row.get('accommodation_nights', '')
        dur_val = None
        nights_val = None
        if not dur_str.isdigit() or int(dur_str) < 1:
            all_errors.append(
                f"budget_estimates.csv (Row {row_num}): trip_duration_days must be an integer >= 1 (got '{dur_str}')"
            )
        else:
            dur_val = int(dur_str)

        if not nights_str.isdigit() or int(nights_str) < 0:
            all_errors.append(
                f"budget_estimates.csv (Row {row_num}): accommodation_nights must be an integer >= 0 (got '{nights_str}')"
            )
        else:
            nights_val = int(nights_str)

        if dur_val is not None and nights_val is not None and nights_val > dur_val:
            all_errors.append(
                f"budget_estimates.csv (Row {row_num}): accommodation_nights ({nights_val}) exceeds trip_duration_days ({dur_val})"
            )

        # Validate required budget metadata
        for req_field in required_budget_text:
            if not row.get(req_field):
                all_errors.append(f"budget_estimates.csv (Row {row_num}): Missing required field '{req_field}'")

        for src_u in _split_multi_urls(row.get('source_urls', '')):
            if not _is_valid_http_url(src_u):
                all_errors.append(f"budget_estimates.csv (Row {row_num}): Invalid source_urls entry '{src_u}'")

        # Validate ISO date format (YYYY-MM-DD)
        date_val = row.get('date_checked', '')
        try:
            datetime.strptime(date_val, '%Y-%m-%d')
        except ValueError:
            all_errors.append(
                f"budget_estimates.csv (Row {row_num}): Invalid date_checked format '{date_val}' (expected YYYY-MM-DD)"
            )

        # Validate non-negative costs and exact 8-component arithmetic sum
        try:
            component_vals = []
            for comp in COST_COMPONENTS:
                raw_comp = row.get(comp, '')
                if raw_comp == '':
                    raise InvalidOperation(f"Empty cost component {comp}")
                val = Decimal(raw_comp)
                if val < 0:
                    all_errors.append(
                        f"budget_estimates.csv (Row {row_num}): Negative monetary value for '{comp}': {val}"
                    )
                component_vals.append(val)

            raw_total = row.get('estimated_total_budget_inr', '')
            if raw_total == '':
                raise InvalidOperation("Empty estimated_total_budget_inr")
            total_budget = Decimal(raw_total)
            if total_budget < 0:
                all_errors.append(
                    f"budget_estimates.csv (Row {row_num}): Negative estimated_total_budget_inr: {total_budget}"
                )

            component_sum = sum(component_vals)
            if component_sum != total_budget:
                all_errors.append(
                    f"budget_estimates.csv (Row {row_num}): Arithmetic mismatch for budget_id {b_id} "
                    f"({city} -> Dest {d_id}): sum of 8 components ({component_sum}) != stated total ({total_budget})"
                )
        except (InvalidOperation, TypeError):
            all_errors.append(f"budget_estimates.csv (Row {row_num}): Missing or non-numeric monetary value detected")

    # Enforce origin-city coverage per destination:
    # - Destinations with 0 budget rows emit an explicit warning (zero-fabrication policy).
    # - Destinations with partial coverage (1-2 origins) are rejected as errors.
    dests_without_budgets = []
    for d_id, cities in sorted(dest_cities_map.items()):
        if not cities:
            dests_without_budgets.append(d_id)
            continue
        missing_cities = EXPECTED_STARTING_CITIES - cities
        if missing_cities:
            all_errors.append(
                f"budget_estimates.csv: destination_id {d_id} missing budget estimate(s) for {sorted(missing_cities)}"
            )
    if dests_without_budgets:
        all_warnings.append(
            f"budget_estimates.csv: {len(dests_without_budgets)} destination(s) have no indicative budget estimates yet "
            f"(IDs: {dests_without_budgets}). No fares were fabricated."
        )

    is_valid = len(all_errors) == 0
    data_dict = {
        'core': [r[1] for r in core_rows],
        'details': [r[1] for r in details_rows],
        'budget': [r[1] for r in budget_rows]
    }
    return is_valid, data_dict, all_errors, all_warnings


def _budget_record_diffs(existing, row):
    """
    Compares all meaningful fields between an existing DB budget_estimates row
    and an incoming CSV row. Returns a list of field names that differ.
    """
    diffs = []
    int_fields = ['trip_duration_days', 'accommodation_nights']
    for f in int_fields:
        if int(existing[f]) != int(row[f]):
            diffs.append(f)

    decimal_fields = COST_COMPONENTS + ['estimated_total_budget_inr']
    for f in decimal_fields:
        if Decimal(str(existing[f])) != Decimal(row[f]):
            diffs.append(f)

    existing_date = existing['date_checked'].strftime('%Y-%m-%d') if hasattr(existing['date_checked'], 'strftime') else str(existing['date_checked'])
    if existing_date != row['date_checked']:
        diffs.append('date_checked')

    str_fields = [
        'transport_mode', 'transport_class', 'target_travel_period',
        'calculation_methodology', 'confidence_level', 'data_status',
        'limitations', 'source_urls'
    ]
    for f in str_fields:
        if (existing.get(f) or '') != (row.get(f) or ''):
            diffs.append(f)

    return diffs


def normalize_legacy_labels(cursor):
    """
    Safely and idempotently normalizes legacy starting_city labels
    ('Kolkata (Howrah Junction)' -> 'Kolkata') in budget_estimates and trip_plans.
    Aborts cleanly if a uniqueness conflict is detected.
    Returns (success: bool, stats: dict, error_msg: str or None).
    """
    stats = {'budget_updated': 0, 'trips_updated': 0, 'methodology_updated': 0}

    cursor.execute(
        "SELECT budget_id, destination_id FROM budget_estimates WHERE starting_city = %s",
        ('Kolkata (Howrah Junction)',)
    )
    legacy_budgets = cursor.fetchall()

    if legacy_budgets:
        dest_ids = [b['destination_id'] for b in legacy_budgets]
        format_strings = ','.join(['%s'] * len(dest_ids))
        cursor.execute(f"""
            SELECT destination_id FROM budget_estimates
            WHERE starting_city = 'Kolkata' AND destination_id IN ({format_strings})
        """, tuple(dest_ids))
        conflicts = cursor.fetchall()

        if conflicts:
            conflict_ids = [c['destination_id'] for c in conflicts]
            return False, stats, f"Uniqueness conflict: Destinations {conflict_ids} already have 'Kolkata' budget rows."

        cursor.execute("""
            UPDATE budget_estimates
            SET starting_city = 'Kolkata',
                calculation_methodology = REPLACE(calculation_methodology, 'Kolkata (Howrah Junction)', 'Kolkata')
            WHERE starting_city = 'Kolkata (Howrah Junction)'
        """)
        stats['budget_updated'] = cursor.rowcount

    cursor.execute("""
        UPDATE budget_estimates
        SET calculation_methodology = REPLACE(calculation_methodology, 'Kolkata (Howrah Junction)', 'Kolkata')
        WHERE calculation_methodology LIKE '%Kolkata (Howrah Junction)%'
    """)
    stats['methodology_updated'] = cursor.rowcount

    cursor.execute(
        "SELECT trip_id FROM trip_plans WHERE starting_city = %s",
        ('Kolkata (Howrah Junction)',)
    )
    legacy_trips = cursor.fetchall()
    if legacy_trips:
        cursor.execute("""
            UPDATE trip_plans
            SET starting_city = 'Kolkata'
            WHERE starting_city = 'Kolkata (Howrah Junction)'
        """)
        stats['trips_updated'] = cursor.rowcount

    return True, stats, None


def reconcile_out_of_scope_destinations(cursor, active_ids):
    """
    Safely deactivates (is_active = 0) any pre-existing destination_core rows outside the
    active CSV whitelist, preserving historical destination_ids, destination_details,
    budget_estimates, and user foreign keys (saved_destinations, trip_plan_destinations).
    Never deletes details/budgets and never touches unrelated user tables.
    """
    stats = {'deactivated': 0, 'details_cleaned': 0, 'budgets_cleaned': 0}
    if not active_ids:
        return stats
    placeholders = ','.join(['%s'] * len(active_ids))
    sorted_ids = sorted(active_ids)
    cursor.execute(
        f"SELECT destination_id FROM destination_core WHERE destination_id NOT IN ({placeholders})",
        tuple(sorted_ids),
    )
    out_ids = [int(r['destination_id']) for r in (cursor.fetchall() or []) if isinstance(r, dict) and 'destination_id' in r]
    if not out_ids:
        return stats

    out_ph = ','.join(['%s'] * len(out_ids))
    cursor.execute(
        f"""
        UPDATE destination_core
        SET is_active = 0,
            serial_no = NULL,
            exclusion_reason = COALESCE(exclusion_reason, 'Archived outside active temple heritage catalogue')
        WHERE destination_id IN ({out_ph}) AND (is_active = 1 OR serial_no IS NOT NULL)
        """,
        tuple(out_ids),
    )
    stats['deactivated'] = cursor.rowcount
    return stats


def import_all_data(base_dir='.', dry_run=False, update_existing_details=False, reconcile=False, strict=False):
    """
    Executes the validated, atomic import into MySQL.
    By default:
    - Does NOT deactivate DB rows missing from CSV (preserving admin-created entries).
      Pass reconcile=True (--reconcile) to archive out-of-scope rows without deleting details/budgets.
    - Reports and skips conflicting rows while importing the remaining new rows.
      Pass strict=True (--strict) to roll back on any conflict.
    - When update_existing_details=True (explicit opt-in), updates changed existing
      destination_details rows field-by-field while refusing any non-empty -> empty overwrite.
    When dry_run=True, inspects conflicts, updates, and potential insertions then rolls back.
    """
    mode_label = "DRY-RUN (no DB changes committed)" if dry_run else "ATOMIC IMPORT"
    if update_existing_details:
        mode_label += " + CONTROLLED DETAILS UPSERT"
    if reconcile:
        mode_label += " + RECONCILE"
    if strict:
        mode_label += " + STRICT"
    print("=" * 60)
    print(f"YatraSetu: CSV Validation & {mode_label}")
    print("=" * 60)

    print("[*] Performing pre-import validation on CSV datasets...")
    is_valid, datasets, errors, warnings = validate_all_datasets(base_dir)

    if warnings:
        print(f"\n[WARN] Warnings ({len(warnings)}):")
        for w in warnings[:10]:
            print(f"    - {w}")

    if not is_valid:
        print(f"\n[ERROR] Validation failed with {len(errors)} errors:")
        for e in errors[:25]:
            print(f"    - {e}")
        return False, {"error": "Validation failed", "errors": errors}

    print(f"[OK] Validation passed: {len(datasets['core'])} destinations, "
          f"{len(datasets['details'])} details, {len(datasets['budget'])} budget estimates.")

    try:
        conn = get_db_connection(include_database=True)
        cursor = conn.cursor(dictionary=True)
    except DatabaseConnectionError as e:
        print(f"\n[ERROR] Cannot connect to database: {e}")
        print("    Please start MySQL and run 'python init_db.py' first.")
        return False, {"error": str(e)}

    stats = {
        'dry_run': dry_run,
        'update_existing_details': update_existing_details,
        'reconcile': reconcile,
        'strict': strict,
        'core': {'inserted': 0, 'skipped': 0, 'rejected': 0},
        'details': {'inserted': 0, 'updated': 0, 'skipped': 0, 'rejected': 0},
        'budget': {'inserted': 0, 'skipped': 0, 'rejected': 0},
        'reconciled': {'deactivated': 0, 'details_cleaned': 0, 'budgets_cleaned': 0},
        'conflicts': [],
        'updated_detail_ids': [],
        'normalization': {'budget_updated': 0, 'trips_updated': 0}
    }

    try:
        norm_ok, norm_stats, norm_err = normalize_legacy_labels(cursor)
        if not norm_ok:
            print(f"\n[ERROR] Legacy normalization aborted: {norm_err}")
            conn.rollback()
            return False, {"error": norm_err}
        if norm_stats['budget_updated'] > 0 or norm_stats['trips_updated'] > 0:
            print(f"[OK] Normalized legacy origin labels: {norm_stats['budget_updated']} budget rows, {norm_stats['trips_updated']} trip plans.")
        stats['normalization'] = norm_stats

        # Step 2: Only deactivate out-of-scope rows when explicitly requested via --reconcile
        if reconcile:
            active_id_set = {int(r['destination_id']) for r in datasets['core']}
            stats['reconciled'] = reconcile_out_of_scope_destinations(cursor, active_id_set)
            if stats['reconciled']['deactivated']:
                print(f"[OK] Reconciled (archived, details/budgets preserved): {stats['reconciled']}")

        # Step 3: Import destination_core
        print("\n[*] Processing destination_core...")
        for row in datasets['core']:
            d_id = int(row['destination_id'])
            sn = int(row['serial_no'])
            cursor.execute("SELECT * FROM destination_core WHERE destination_id = %s", (d_id,))
            existing = cursor.fetchone()

            if existing:
                diffs = []
                if existing.get('serial_no') is None or int(existing['serial_no']) != sn:
                    diffs.append('serial_no')
                diffs.extend(
                    f for f in ['place_name', 'locality_city', 'district', 'state_ut', 'category', 'phase', 'region_group', 'temple_tradition']
                    if (existing.get(f) or '') != (row.get(f) or '')
                )
                if not diffs:
                    stats['core']['skipped'] += 1
                else:
                    msg = f"destination_core id={d_id} differs on fields {diffs}: existing '{existing['place_name']}' vs CSV '{row['place_name']}'"
                    print(f"[!] Conflict: {msg}")
                    stats['conflicts'].append(msg)
                    stats['core']['rejected'] += 1
            else:
                cursor.execute("""
                    INSERT INTO destination_core (destination_id, serial_no, place_name, locality_city, district, state_ut, category, is_active, phase, region_group, temple_tradition)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 1, %s, %s, %s)
                """, (d_id, sn, row['place_name'], row['locality_city'], row['district'], row['state_ut'], row['category'], row['phase'], row['region_group'], row['temple_tradition']))
                stats['core']['inserted'] += 1

        # Step 4: Import destination_details
        print("[*] Processing destination_details...")
        for row in datasets['details']:
            d_id = int(row['destination_id'])
            cursor.execute("SELECT * FROM destination_details WHERE destination_id = %s", (d_id,))
            existing = cursor.fetchone()

            if existing:
                detail_fields = [
                    'description', 'best_time_to_visit', 'how_to_reach', 'major_attractions',
                    'entry_fee_text', 'opening_hours_text', 'primary_official_source_url',
                    'supporting_source_urls', 'local_languages'
                ]
                diffs = [f for f in detail_fields if (existing.get(f) or '') != (row.get(f) or '')]
                if not diffs:
                    stats['details']['skipped'] += 1
                elif update_existing_details:
                    unsafe_blank = [
                        f for f in diffs
                        if (existing.get(f) or '').strip() and not (row.get(f) or '').strip()
                    ]
                    if unsafe_blank:
                        msg = (
                            f"destination_details destination_id={d_id} refused unsafe non-empty -> empty "
                            f"overwrite on fields {unsafe_blank}"
                        )
                        print(f"[!] Conflict: {msg}")
                        stats['conflicts'].append(msg)
                        stats['details']['rejected'] += 1
                    else:
                        set_clause = ', '.join(f"{f} = %s" for f in diffs)
                        params = [
                            (row[f] or None) if f == 'supporting_source_urls' else row[f]
                            for f in diffs
                        ] + [d_id]
                        cursor.execute(
                            f"UPDATE destination_details SET {set_clause} WHERE destination_id = %s",
                            tuple(params),
                        )
                        stats['details']['updated'] += 1
                        stats['updated_detail_ids'].append((d_id, diffs))
                else:
                    msg = f"destination_details destination_id={d_id} differs on fields {diffs}"
                    print(f"[!] Conflict: {msg}")
                    stats['conflicts'].append(msg)
                    stats['details']['rejected'] += 1
            else:
                cursor.execute("""
                    INSERT INTO destination_details (
                        destination_id, description, best_time_to_visit, how_to_reach,
                        major_attractions, entry_fee_text, opening_hours_text,
                        primary_official_source_url, supporting_source_urls, local_languages
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    d_id, row['description'], row['best_time_to_visit'], row['how_to_reach'],
                    row['major_attractions'], row['entry_fee_text'], row['opening_hours_text'],
                    row['primary_official_source_url'], row['supporting_source_urls'] or None, row['local_languages']
                ))
                stats['details']['inserted'] += 1

        # Step 5: Import budget_estimates (compares ALL 22 meaningful fields)
        print("[*] Processing budget_estimates...")
        for row in datasets['budget']:
            b_id = int(row['budget_id'])
            d_id = int(row['destination_id'])
            city = row['starting_city']

            cursor.execute(
                "SELECT * FROM budget_estimates WHERE destination_id = %s AND starting_city = %s",
                (d_id, city)
            )
            existing = cursor.fetchone()

            if existing:
                diffs = _budget_record_diffs(existing, row)
                if not diffs:
                    stats['budget']['skipped'] += 1
                else:
                    msg = f"budget_estimates dest={d_id}, city='{city}' differs on fields {diffs}"
                    print(f"[!] Conflict: {msg}")
                    stats['conflicts'].append(msg)
                    stats['budget']['rejected'] += 1
            else:
                cursor.execute("""
                    INSERT INTO budget_estimates (
                        budget_id, destination_id, starting_city, trip_duration_days,
                        accommodation_nights, transport_mode, transport_class,
                        target_travel_period, long_distance_round_trip_cost_inr,
                        onward_transport_cost_inr, local_transport_cost_inr,
                        accommodation_cost_inr, food_and_water_cost_inr,
                        entry_and_mandatory_fees_inr, other_essential_cost_inr,
                        contingency_cost_inr, estimated_total_budget_inr,
                        calculation_methodology, confidence_level, date_checked,
                        data_status, limitations, source_urls
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                """, (
                    b_id, d_id, city, int(row['trip_duration_days']),
                    int(row['accommodation_nights']), row['transport_mode'], row['transport_class'],
                    row['target_travel_period'], Decimal(row['long_distance_round_trip_cost_inr']),
                    Decimal(row['onward_transport_cost_inr']), Decimal(row['local_transport_cost_inr']),
                    Decimal(row['accommodation_cost_inr']), Decimal(row['food_and_water_cost_inr']),
                    Decimal(row['entry_and_mandatory_fees_inr']), Decimal(row['other_essential_cost_inr']),
                    Decimal(row['contingency_cost_inr']), Decimal(row['estimated_total_budget_inr']),
                    row['calculation_methodology'], row['confidence_level'], row['date_checked'],
                    row['data_status'], row['limitations'], row['source_urls']
                ))
                stats['budget']['inserted'] += 1

        total_rejected = stats['core']['rejected'] + stats['details']['rejected'] + stats['budget']['rejected']
        print("\n" + "=" * 60)
        print("IMPORT SUMMARY" + (" (DRY RUN)" if dry_run else "") + ":")
        print(f"  destination_core:     Inserted {stats['core']['inserted']}, Skipped {stats['core']['skipped']}, Rejected {stats['core']['rejected']}")
        if update_existing_details:
            print(f"  destination_details:  Inserted {stats['details']['inserted']}, Updated {stats['details']['updated']}, Skipped {stats['details']['skipped']}, Rejected {stats['details']['rejected']}")
        else:
            print(f"  destination_details:  Inserted {stats['details']['inserted']}, Skipped {stats['details']['skipped']}, Rejected {stats['details']['rejected']}")
        print(f"  budget_estimates:     Inserted {stats['budget']['inserted']}, Skipped {stats['budget']['skipped']}, Rejected {stats['budget']['rejected']}")
        if stats['normalization']['budget_updated'] > 0 or stats['normalization']['trips_updated'] > 0:
            print(f"  normalization:        Normalized {stats['normalization']['budget_updated']} budget rows, {stats['normalization']['trips_updated']} trip plans")
        print("=" * 60)

        if total_rejected > 0 and strict:
            print(f"[!] {total_rejected} conflicting record(s) encountered (--strict). Rolling back without overwriting existing data.")
            conn.rollback()
            return False, stats

        if total_rejected > 0:
            print(f"[WARN] {total_rejected} conflicting record(s) were reported and skipped without overwriting existing data; remaining rows proceed.")

        if dry_run:
            conn.rollback()
            print("[OK] Dry-run completed cleanly. All database changes rolled back.")
            return True, stats

        conn.commit()
        print("[OK] Import transaction successfully committed.")
        return True, stats

    except Exception as e:
        conn.rollback()
        print(f"[ERROR] Error during database transaction: {e}")
        return False, {"error": str(e)}
    finally:
        cursor.close()
        conn.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description="YatraSetu CSV Dataset Validator & MySQL Importer")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--validate-only', action='store_true', help="Validate CSV datasets only (no DB connection)")
    mode.add_argument('--dry-run', action='store_true', help="Run full DB validation & conflict check, then rollback")
    mode.add_argument('--apply', action='store_true', help="Apply validated datasets atomically to MySQL (default)")
    parser.add_argument('--base-dir', default='.', help="Directory containing the CSV datasets (default: .)")
    parser.add_argument(
        '--update-existing-details',
        action='store_true',
        help="Explicitly allow controlled field-by-field updates of existing destination_details rows (refuses non-empty -> empty overwrites).",
    )
    parser.add_argument(
        '--reconcile',
        action='store_true',
        help="Explicitly archive (is_active=0, serial_no=NULL) DB destinations missing from CSV without deleting details or budgets.",
    )
    parser.add_argument(
        '--strict',
        action='store_true',
        help="Roll back the entire transaction if any conflicting row is encountered instead of skipping differing rows.",
    )
    args = parser.parse_args(argv)

    if args.validate_only:
        is_valid, datasets, errors, warnings = validate_all_datasets(args.base_dir)
        for w in warnings:
            print(f"[WARN] {w}")
        if not is_valid:
            print(f"[ERROR] Validation failed with {len(errors)} error(s):")
            for e in errors[:30]:
                print(f"  - {e}")
            return 1
        print(
            f"[OK] Validation passed: {len(datasets['core'])} destinations, "
            f"{len(datasets['details'])} details, {len(datasets['budget'])} budget estimates."
        )
        return 0

    success, _ = import_all_data(
        base_dir=args.base_dir,
        dry_run=args.dry_run,
        update_existing_details=args.update_existing_details,
        reconcile=args.reconcile,
        strict=args.strict,
    )
    return 0 if success else 1


if __name__ == '__main__':
    sys.exit(main())
