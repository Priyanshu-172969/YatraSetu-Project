"""
blueprints/admin.py - Protected Administrator Workspace & Legacy-Trip Governance
Strictly isolated from registered traveller accounts (`user_id` never grants admin rights).
"""

import hmac
import time
from datetime import date
from decimal import Decimal, InvalidOperation
from flask import abort, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.exceptions import HTTPException
from db import DatabaseConnectionError, escape_like
from services.auth_helpers import (
    admin_required,
    clear_admin_session,
    compute_admin_fingerprint,
    ensure_csrf_token,
    is_admin_configured,
    is_admin_session_valid,
)
from services.catalog_service import ALLOWED_STATES, ALLOWED_TEMPLE_CATEGORIES, derive_phase_and_region
from services.db_proxy import execute_query, fetch_all, fetch_one, get_db_cursor
from services.rate_limit import check_and_consume, get_client_ip, reset_limit
from services.security import is_safe_redirect_url, is_valid_http_url, mask_ip, normalize_email, verify_password


def _split_urls(raw):
    if not raw:
        return []
    return [u.strip() for u in str(raw).replace(';', '|').split('|') if u.strip()]


def admin_login():
    if is_admin_session_valid():
        return redirect(url_for('manage_destinations'))

    next_param = request.form.get('next', '') if request.method == 'POST' else request.args.get('next', '')
    safe_next = next_param if is_safe_redirect_url(next_param) else ''

    if request.method == 'POST':
        client_ip = get_client_ip(request, int(current_app.config.get('TRUSTED_PROXY_COUNT', 0)))
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not is_admin_configured():
            current_app.logger.error("Admin login rejected: ADMIN_USERNAME or ADMIN_PASSWORD_HASH is not configured.")
            flash("Administrator sign-in is currently unavailable until server setup is completed.", "error")
            return render_template('admin/login.html', next_url=safe_next, submitted_username=username), 503

        if not check_and_consume('admin_login_ip', client_ip, limit=5, window_seconds=300):
            current_app.logger.warning("Admin login rate limit triggered from subnet=%s", mask_ip(client_ip))
            flash("Too many failed login attempts. Please wait a few minutes before trying again.", "error")
            return render_template('admin/login.html', next_url=safe_next, submitted_username=username), 429

        if not username or not password:
            flash("Both username and password are required.", "error")
            return render_template('admin/login.html', next_url=safe_next, submitted_username=username), 400

        expected_user = (current_app.config.get('ADMIN_USERNAME') or '').strip()
        expected_hash = (current_app.config.get('ADMIN_PASSWORD_HASH') or '').strip()

        user_matches = hmac.compare_digest(username.encode('utf-8'), expected_user.encode('utf-8'))
        pass_matches = verify_password(expected_hash, password)

        if user_matches and pass_matches:
            reset_limit('admin_login_ip', client_ip)
            session.clear()
            session['is_admin'] = True
            session['admin_role'] = 'admin'
            session['admin_username'] = expected_user
            session['admin_cred_fp'] = compute_admin_fingerprint()
            session['admin_issued_at'] = time.time()
            session.permanent = True
            ensure_csrf_token()

            current_app.logger.info("Admin login succeeded for role='admin' from subnet=%s", mask_ip(client_ip))
            flash(f"Welcome back, {expected_user}. Administrative access granted.", "success")
            return redirect(safe_next if safe_next else url_for('manage_destinations'))

        masked_user = (username[:1] + '***') if username else '***'
        current_app.logger.warning("Failed admin login attempt (user=%s) from subnet=%s", masked_user, mask_ip(client_ip))
        flash("Invalid administrator username or password.", "error")
        return render_template('admin/login.html', next_url=safe_next, submitted_username=username), 401

    return render_template('admin/login.html', next_url=safe_next, submitted_username='')


def admin_logout():
    was_admin = bool(session.get('is_admin'))
    clear_admin_session()
    session.clear()
    ensure_csrf_token()
    if was_admin:
        current_app.logger.info("Admin logout succeeded")
        flash("You have been signed out of the administrative workspace.", "success")
    return redirect(url_for('home'))


@admin_required
def manage_destinations():
    try:
        import math
        search_query = request.args.get('q', '').strip()[:120]
        selected_state = request.args.get('state', '').strip()[:100]
        selected_category = request.args.get('category', '').strip()[:100]
        selected_status = request.args.get('status', 'active').strip().lower()
        if selected_status not in ('active', 'archived', 'all'):
            selected_status = 'active'
        try:
            page = max(1, int(request.args.get('page', 1)))
        except (ValueError, TypeError):
            page = 1
        per_page = 20

        where_clauses = []
        if selected_status == 'active':
            where_clauses.append("c.is_active = 1")
        elif selected_status == 'archived':
            where_clauses.append("c.is_active = 0")
        params = []
        if search_query:
            like_pat = f"%{escape_like(search_query)}%"
            where_clauses.append(
                "(c.place_name LIKE %s ESCAPE '\\\\' "
                "OR c.locality_city LIKE %s ESCAPE '\\\\' "
                "OR c.district LIKE %s ESCAPE '\\\\' "
                "OR c.state_ut LIKE %s ESCAPE '\\\\' "
                "OR c.category LIKE %s ESCAPE '\\\\')"
            )
            params.extend([like_pat, like_pat, like_pat, like_pat, like_pat])
        if selected_state:
            where_clauses.append("c.state_ut = %s")
            params.append(selected_state)
        if selected_category:
            where_clauses.append("c.category = %s")
            params.append(selected_category)

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        count_row = fetch_one(f"SELECT COUNT(*) AS c FROM destination_core c {where_sql}", params)
        total_matches = int(count_row['c']) if count_row and 'c' in count_row else 0
        total_pages = max(1, math.ceil(total_matches / per_page))
        if page > total_pages:
            page = total_pages
        offset = (page - 1) * per_page

        destinations = fetch_all(f"""
            SELECT c.serial_no, c.destination_id, c.place_name, c.locality_city, c.district, c.state_ut, c.category,
                   c.is_active, c.exclusion_reason,
                   COUNT(DISTINCT s.trip_id) AS active_trip_count,
                   COUNT(DISTINCT s.stop_id) AS active_trip_stops,
                   MAX(CASE WHEN d.destination_id IS NOT NULL THEN 1 ELSE 0 END) AS has_details,
                   COUNT(DISTINCT b.budget_id) AS budget_count
            FROM destination_core c
            LEFT JOIN destination_details d ON c.destination_id = d.destination_id
            LEFT JOIN budget_estimates b ON c.destination_id = b.destination_id
            LEFT JOIN trip_plan_destinations s ON c.destination_id = s.destination_id
            {where_sql}
            GROUP BY c.serial_no, c.destination_id, c.place_name, c.locality_city, c.district, c.state_ut, c.category, c.is_active, c.exclusion_reason
            ORDER BY c.is_active DESC, c.serial_no ASC, c.destination_id ASC
            LIMIT %s OFFSET %s
        """, params + [per_page, offset])

        states = [row['state_ut'] for row in fetch_all("SELECT DISTINCT state_ut FROM destination_core WHERE is_active = 1 ORDER BY state_ut ASC") if isinstance(row, dict) and 'state_ut' in row]
        categories = [row['category'] for row in fetch_all("SELECT DISTINCT category FROM destination_core WHERE is_active = 1 ORDER BY category ASC") if isinstance(row, dict) and 'category' in row]
        category_distribution = fetch_all("""
            SELECT category, COUNT(*) AS dest_count
            FROM destination_core
            WHERE is_active = 1
            GROUP BY category
            ORDER BY dest_count DESC, category ASC
        """)

        total_destinations = fetch_one("SELECT COUNT(*) AS c FROM destination_core WHERE is_active = 1")['c']
        archived_count = fetch_one("SELECT COUNT(*) AS c FROM destination_core WHERE is_active = 0")['c']
        total_states = fetch_one("SELECT COUNT(DISTINCT state_ut) AS c FROM destination_core WHERE is_active = 1")['c']
        total_details = fetch_one("""
            SELECT COUNT(*) AS c FROM destination_details d
            INNER JOIN destination_core c ON d.destination_id = c.destination_id
            WHERE c.is_active = 1
        """)['c']
        total_budget_dests = fetch_one("""
            SELECT COUNT(DISTINCT b.destination_id) AS c FROM budget_estimates b
            INNER JOIN destination_core c ON b.destination_id = c.destination_id
            WHERE c.is_active = 1
        """)['c']
        legacy_trip_count = fetch_one("SELECT COUNT(*) AS c FROM trip_plans WHERE user_id IS NULL")['c']

        get_img = current_app.jinja_env.globals.get('get_destination_image')
        all_ids_rows = fetch_all("SELECT destination_id FROM destination_core WHERE is_active = 1")
        images_present = sum(1 for r in all_ids_rows if isinstance(r, dict) and 'destination_id' in r and get_img and get_img(r['destination_id']) is not None)

        admin_stats = {
            'total_destinations': total_destinations,
            'archived_count': archived_count,
            'total_states': total_states,
            'total_categories': len(category_distribution),
            'total_details': total_details,
            'total_budget_dests': total_budget_dests,
            'images_present': images_present,
            'legacy_trip_count': legacy_trip_count,
        }

        return render_template(
            'destinations/manage.html',
            destinations=destinations,
            search_query=search_query,
            selected_state=selected_state,
            selected_category=selected_category,
            selected_status=selected_status,
            states=states,
            categories=categories,
            category_distribution=category_distribution,
            admin_stats=admin_stats,
            current_page=page,
            total_pages=total_pages,
            total_matches=total_matches,
        )
    except DatabaseConnectionError:
        current_app.logger.error("Admin manage_destinations DB unavailable")
        return render_template('errors/db_unavailable.html'), 503


_DEST_MAX_LENGTHS = {
    'place_name': 150,
    'locality_city': 150,
    'district': 100,
    'state_ut': 100,
    'category': 100,
    'temple_tradition': 80,
    'best_time_to_visit': 500,
    'entry_fee_text': 500,
    'opening_hours_text': 500,
    'primary_official_source_url': 500,
    'local_languages': 255,
    'description': 10000,
    'how_to_reach': 5000,
    'major_attractions': 5000,
    'supporting_source_urls': 4000,
}


def _extract_destination_form():
    fields = [
        'place_name', 'locality_city', 'district', 'state_ut', 'category', 'temple_tradition',
        'description', 'best_time_to_visit', 'how_to_reach', 'major_attractions',
        'entry_fee_text', 'opening_hours_text', 'primary_official_source_url',
        'supporting_source_urls', 'local_languages',
    ]
    return {f: request.form.get(f, '').strip() for f in fields}


def _validate_destination_form(data):
    """Validates required fields, allowed State/UT & Category lists, URL schemes, and DB column max lengths."""
    required_keys = [k for k in data if k not in ('supporting_source_urls', 'temple_tradition')]
    if any(not data[k] for k in required_keys):
        return "All required fields marked with an asterisk (*) must be filled."
    for key, max_len in _DEST_MAX_LENGTHS.items():
        if len(data.get(key) or '') > max_len:
            label = key.replace('_', ' ').title()
            return f"{label} must not exceed {max_len} characters."
    if data['state_ut'] not in ALLOWED_STATES:
        return "Please select a valid Indian State or Union Territory from the allowed list."
    if data['category'] not in ALLOWED_TEMPLE_CATEGORIES:
        return "Please select a valid temple category from the allowed list."
    if not is_valid_http_url(data['primary_official_source_url']):
        return "Primary official portal URL must be a valid web address starting with http:// or https://"
    if data['supporting_source_urls']:
        for u in _split_urls(data['supporting_source_urls']):
            if not is_valid_http_url(u):
                return "Supporting source URLs must be valid web addresses starting with http:// or https:// (separated by | if multiple)."
    return None


@admin_required
def destination_create():
    try:
        if request.method == 'POST':
            data = _extract_destination_form()
            err = _validate_destination_form(data)
            if err:
                flash(err, "error")
                return render_template('destinations/form.html', destination=request.form, is_edit=False), 400

            phase, region_group = derive_phase_and_region(data['state_ut'])
            tradition = data['temple_tradition'] or None

            with get_db_cursor(commit=True) as cursor:
                cursor.execute("SELECT COALESCE(MAX(serial_no), 0) + 1 AS next_sn FROM destination_core WHERE is_active = 1 FOR UPDATE")
                next_sn_row = cursor.fetchone()
                next_sn = int(next_sn_row['next_sn']) if isinstance(next_sn_row, dict) and next_sn_row.get('next_sn') else 1
                cursor.execute("""
                    INSERT INTO destination_core (
                        serial_no, place_name, locality_city, district, state_ut, category,
                        phase, region_group, temple_tradition
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    next_sn, data['place_name'], data['locality_city'], data['district'],
                    data['state_ut'], data['category'], phase, region_group, tradition,
                ))
                dest_id = cursor.lastrowid
                cursor.execute("""
                    INSERT INTO destination_details (
                        destination_id, description, best_time_to_visit, how_to_reach,
                        major_attractions, entry_fee_text, opening_hours_text,
                        primary_official_source_url, supporting_source_urls, local_languages
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    dest_id, data['description'], data['best_time_to_visit'], data['how_to_reach'],
                    data['major_attractions'], data['entry_fee_text'], data['opening_hours_text'],
                    data['primary_official_source_url'], data['supporting_source_urls'] or None, data['local_languages']
                ))

            current_app.logger.info("Admin created destination_id=%s region=%s", dest_id, region_group)
            flash(f"Destination '{data['place_name']}' successfully created in database!", "success")
            return redirect(url_for('destination_detail', destination_id=dest_id))

        return render_template('destinations/form.html', destination=None, is_edit=False)
    except DatabaseConnectionError:
        current_app.logger.error("Admin destination_create DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except HTTPException:
        raise
    except Exception as e:
        current_app.logger.error("Error creating destination: %s", type(e).__name__)
        flash("An error occurred while creating the destination. Please check your inputs.", "error")
        return render_template('destinations/form.html', destination=request.form, is_edit=False)


@admin_required
def destination_edit(destination_id):
    try:
        destination = fetch_one("""
            SELECT c.*, d.description, d.best_time_to_visit, d.how_to_reach, d.major_attractions,
                   d.entry_fee_text, d.opening_hours_text, d.primary_official_source_url,
                   d.supporting_source_urls, d.local_languages
            FROM destination_core c
            LEFT JOIN destination_details d ON c.destination_id = d.destination_id
            WHERE c.destination_id = %s
        """, (destination_id,))
        if not destination:
            abort(404)

        if request.method == 'POST':
            data = _extract_destination_form()
            form_data = dict(request.form)
            form_data['destination_id'] = destination_id
            err = _validate_destination_form(data)
            if err:
                flash(err, "error")
                return render_template('destinations/form.html', destination=form_data, is_edit=True), 400

            phase, region_group = derive_phase_and_region(data['state_ut'])
            tradition = data['temple_tradition'] or destination.get('temple_tradition')

            with get_db_cursor(commit=True) as cursor:
                cursor.execute("""
                    UPDATE destination_core
                    SET place_name = %s, locality_city = %s, district = %s, state_ut = %s,
                        category = %s, phase = %s, region_group = %s, temple_tradition = %s
                    WHERE destination_id = %s
                """, (
                    data['place_name'], data['locality_city'], data['district'], data['state_ut'],
                    data['category'], phase, region_group, tradition, destination_id,
                ))
                cursor.execute("SELECT destination_id FROM destination_details WHERE destination_id = %s", (destination_id,))
                if cursor.fetchone():
                    cursor.execute("""
                        UPDATE destination_details
                        SET description = %s, best_time_to_visit = %s, how_to_reach = %s,
                            major_attractions = %s, entry_fee_text = %s, opening_hours_text = %s,
                            primary_official_source_url = %s, supporting_source_urls = %s, local_languages = %s
                        WHERE destination_id = %s
                    """, (
                        data['description'], data['best_time_to_visit'], data['how_to_reach'],
                        data['major_attractions'], data['entry_fee_text'], data['opening_hours_text'],
                        data['primary_official_source_url'], data['supporting_source_urls'] or None,
                        data['local_languages'], destination_id
                    ))
                else:
                    cursor.execute("""
                        INSERT INTO destination_details (
                            destination_id, description, best_time_to_visit, how_to_reach,
                            major_attractions, entry_fee_text, opening_hours_text,
                            primary_official_source_url, supporting_source_urls, local_languages
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        destination_id, data['description'], data['best_time_to_visit'], data['how_to_reach'],
                        data['major_attractions'], data['entry_fee_text'], data['opening_hours_text'],
                        data['primary_official_source_url'], data['supporting_source_urls'] or None,
                        data['local_languages']
                    ))

            current_app.logger.info("Admin updated destination_id=%s", destination_id)
            flash(f"Destination '{data['place_name']}' successfully updated!", "success")
            return redirect(url_for('destination_detail', destination_id=destination_id))

        return render_template('destinations/form.html', destination=destination, is_edit=True)
    except DatabaseConnectionError:
        current_app.logger.error("Admin destination_edit DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except HTTPException:
        raise
    except Exception as e:
        current_app.logger.error("Error updating destination %s: %s", destination_id, type(e).__name__)
        flash("An error occurred while updating the destination.", "error")
        form_data = dict(request.form)
        form_data['destination_id'] = destination_id
        return render_template('destinations/form.html', destination=form_data, is_edit=True)


@admin_required
def destination_delete(destination_id):
    """Archives a destination (is_active=0, serial_no=NULL) instead of hard-deleting, keeping FK & CSV history safe."""
    try:
        trip_ref = fetch_one("""
            SELECT COUNT(DISTINCT s.trip_id) AS trip_count, COUNT(s.stop_id) AS stop_count
            FROM trip_plan_destinations s
            WHERE s.destination_id = %s
        """, (destination_id,))
        if trip_ref and int(trip_ref.get('trip_count') or 0) > 0:
            t_count = int(trip_ref['trip_count'])
            s_count = int(trip_ref.get('stop_count') or t_count)
            trip_word = "trip plan" if t_count == 1 else "trip plans"
            stop_word = "stop" if s_count == 1 else "stops"
            flash(
                f"Cannot archive destination: it is currently referenced by {t_count} {trip_word} ({s_count} {stop_word}). "
                f"Please remove it from those itineraries before archiving it.",
                "error"
            )
            return redirect(url_for('manage_destinations'))

        dest = fetch_one("SELECT place_name, is_active FROM destination_core WHERE destination_id = %s", (destination_id,))
        if dest:
            if not dest.get('is_active', 1):
                flash(f"Destination '{dest['place_name']}' is already archived.", "info")
                return redirect(url_for('manage_destinations', status='archived'))
            execute_query(
                "UPDATE destination_core SET is_active = 0, serial_no = NULL, exclusion_reason = %s WHERE destination_id = %s",
                ('Archived by administrator', destination_id),
            )
            current_app.logger.info("Admin archived destination_id=%s", destination_id)
            flash(f"Destination '{dest['place_name']}' was archived and hidden from public listings. You can restore it anytime.", "success")
        return redirect(url_for('manage_destinations'))
    except Exception as e:
        current_app.logger.error("Error archiving destination %s: %s", destination_id, type(e).__name__)
        flash("An unexpected error occurred while archiving the destination.", "error")
        return redirect(url_for('manage_destinations'))


@admin_required
def destination_restore(destination_id):
    """Restores an archived destination back into the active catalogue with the next available serial_no."""
    try:
        dest = fetch_one("SELECT place_name, is_active FROM destination_core WHERE destination_id = %s", (destination_id,))
        if not dest:
            abort(404)
        if dest.get('is_active'):
            flash(f"Destination '{dest['place_name']}' is already active.", "info")
            return redirect(url_for('manage_destinations'))
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("SELECT COALESCE(MAX(serial_no), 0) + 1 AS next_sn FROM destination_core WHERE is_active = 1 FOR UPDATE")
            row = cursor.fetchone()
            next_sn = int(row['next_sn']) if isinstance(row, dict) and row.get('next_sn') else 1
            cursor.execute(
                "UPDATE destination_core SET is_active = 1, serial_no = %s, exclusion_reason = NULL WHERE destination_id = %s",
                (next_sn, destination_id),
            )
        current_app.logger.info("Admin restored destination_id=%s serial_no=%s", destination_id, next_sn)
        flash(f"Destination '{dest['place_name']}' was restored to the active catalogue (No. {next_sn}).", "success")
        return redirect(url_for('manage_destinations', status='active'))
    except DatabaseConnectionError:
        current_app.logger.error("Admin destination_restore DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except HTTPException:
        raise
    except Exception as e:
        current_app.logger.error("Error restoring destination %s: %s", destination_id, type(e).__name__)
        flash("An unexpected error occurred while restoring the destination.", "error")
        return redirect(url_for('manage_destinations', status='archived'))


@admin_required
def manage_legacy_trips():
    """Admin-only view of pre-V3 unassigned trip_plans (user_id IS NULL)."""
    try:
        legacy_trips = fetch_all("""
            SELECT t.trip_id, t.trip_name, t.starting_city, t.planned_duration_days, t.notes,
                   t.created_at, COUNT(s.stop_id) AS total_stops
            FROM trip_plans t
            LEFT JOIN trip_plan_destinations s ON t.trip_id = s.trip_id
            WHERE t.user_id IS NULL
            GROUP BY t.trip_id, t.trip_name, t.starting_city, t.planned_duration_days, t.notes, t.created_at
            ORDER BY t.created_at DESC
        """)
        return render_template('admin/legacy_trips.html', legacy_trips=legacy_trips)
    except DatabaseConnectionError:
        current_app.logger.error("Admin legacy_trips DB unavailable")
        return render_template('errors/db_unavailable.html'), 503


@admin_required
def assign_legacy_trip(trip_id):
    """Assigns a pre-V3 unassigned trip (user_id IS NULL) to an existing verified user by email."""
    target_email = normalize_email(request.form.get('owner_email'))
    if not target_email:
        flash("Enter the target registered user's email address.", "error")
        return redirect(url_for('manage_legacy_trips'))

    try:
        trip = fetch_one("SELECT trip_id, trip_name FROM trip_plans WHERE trip_id = %s AND user_id IS NULL", (trip_id,))
        if not trip:
            flash("Legacy unassigned itinerary not found.", "error")
            return redirect(url_for('manage_legacy_trips'))

        user = fetch_one("SELECT user_id, display_name, email FROM users WHERE email = %s AND is_active = 1", (target_email,))
        if not user:
            flash("No active registered user account matches that email.", "error")
            return redirect(url_for('manage_legacy_trips'))

        execute_query(
            "UPDATE trip_plans SET user_id = %s WHERE trip_id = %s AND user_id IS NULL",
            (user['user_id'], trip_id)
        )
        current_app.logger.info("Admin assigned legacy trip_id=%s to user_id=%s", trip_id, user['user_id'])
        flash(f"Assigned legacy itinerary '{trip['trip_name']}' to {user['display_name']}.", "success")
        return redirect(url_for('manage_legacy_trips'))
    except Exception as e:
        current_app.logger.error("Error assigning legacy trip %s: %s", trip_id, type(e).__name__)
        flash("Could not assign legacy itinerary. Please try again.", "error")
        return redirect(url_for('manage_legacy_trips'))


@admin_required
def delete_legacy_trip(trip_id):
    try:
        trip = fetch_one("SELECT trip_name FROM trip_plans WHERE trip_id = %s AND user_id IS NULL", (trip_id,))
        if not trip:
            flash("Legacy unassigned itinerary not found.", "error")
            return redirect(url_for('manage_legacy_trips'))
        execute_query("DELETE FROM trip_plans WHERE trip_id = %s AND user_id IS NULL", (trip_id,))
        current_app.logger.info("Admin deleted legacy trip_id=%s", trip_id)
        flash(f"Deleted legacy itinerary '{trip['trip_name']}'.", "success")
        return redirect(url_for('manage_legacy_trips'))
    except Exception as e:
        current_app.logger.error("Error deleting legacy trip %s: %s", trip_id, type(e).__name__)
        flash("Could not delete legacy itinerary.", "error")
        return redirect(url_for('manage_legacy_trips'))


# ----------------------------------------------------------------------------
# Admin Budget Estimates CRUD (E1) — server computes exact Decimal total
# ----------------------------------------------------------------------------
_BUDGET_COST_FIELDS = (
    ('long_distance_round_trip_cost_inr', 'Long-distance round-trip transit'),
    ('onward_transport_cost_inr', 'Onward transport'),
    ('local_transport_cost_inr', 'Local transport'),
    ('accommodation_cost_inr', 'Accommodation'),
    ('food_and_water_cost_inr', 'Food and water'),
    ('entry_and_mandatory_fees_inr', 'Entry and mandatory fees'),
    ('other_essential_cost_inr', 'Other essentials'),
    ('contingency_cost_inr', 'Contingency buffer'),
)
_BUDGET_MAX_COMPONENT = Decimal('99999999.99')


def _parse_budget_form(require_dest=True):
    errors = []
    dest_id = None
    dest_raw = (request.form.get('destination_id') or '').strip()
    if require_dest:
        if not (dest_raw and dest_raw.isascii() and dest_raw.isdigit() and int(dest_raw) > 0):
            errors.append("Select a valid active destination.")
        else:
            dest_id = int(dest_raw)

    starting_city = (request.form.get('starting_city') or '').strip()
    if not starting_city or len(starting_city) > 100:
        errors.append("Starting city is required (1 to 100 characters).")

    try:
        trip_days = int((request.form.get('trip_duration_days') or '').strip())
        if trip_days < 1 or trip_days > 90:
            errors.append("Trip duration must be between 1 and 90 days.")
    except (ValueError, TypeError):
        trip_days = None
        errors.append("Trip duration must be a valid integer (1–90).")

    try:
        nights = int((request.form.get('accommodation_nights') or '').strip())
        if nights < 0 or (trip_days is not None and nights > trip_days):
            errors.append("Accommodation nights must be between 0 and trip duration days.")
    except (ValueError, TypeError):
        nights = None
        errors.append("Accommodation nights must be a valid integer.")

    transport_mode = (request.form.get('transport_mode') or '').strip()
    transport_class = (request.form.get('transport_class') or '').strip()
    target_travel_period = (request.form.get('target_travel_period') or '').strip()
    calculation_methodology = (request.form.get('calculation_methodology') or '').strip()
    confidence_level = (request.form.get('confidence_level') or '').strip()
    data_status = (request.form.get('data_status') or '').strip()
    limitations = (request.form.get('limitations') or '').strip()
    source_urls = (request.form.get('source_urls') or '').strip()
    date_raw = (request.form.get('date_checked') or '').strip()

    for label, val, max_len in (
        ('Transport mode', transport_mode, 255),
        ('Transport class', transport_class, 255),
        ('Target travel period', target_travel_period, 255),
        ('Confidence level', confidence_level, 100),
        ('Data status', data_status, 100),
    ):
        if not val or len(val) > max_len:
            errors.append(f"{label} is required (up to {max_len} characters).")
    if not calculation_methodology:
        errors.append("Calculation methodology is required.")

    try:
        parsed_date = date.fromisoformat(date_raw)
        date_checked = parsed_date.isoformat()
    except ValueError:
        date_checked = date_raw
        errors.append("Date checked must be a valid YYYY-MM-DD date.")

    if source_urls:
        for u in _split_urls(source_urls):
            if not is_valid_http_url(u):
                errors.append("Source URLs must start with http:// or https:// (separated by | if multiple).")
                break

    costs = {}
    total = Decimal('0.00')
    for key, label in _BUDGET_COST_FIELDS:
        raw_val = (request.form.get(key) or '').strip()
        try:
            d_val = Decimal(raw_val)
            if not d_val.is_finite() or d_val < 0 or d_val > _BUDGET_MAX_COMPONENT:
                raise InvalidOperation()
            d_val = d_val.quantize(Decimal('0.01'))
            costs[key] = d_val
            total += d_val
        except (InvalidOperation, ValueError):
            errors.append(f"{label} must be a non-negative number.")

    data = {
        'destination_id': dest_id,
        'starting_city': starting_city,
        'trip_duration_days': trip_days,
        'accommodation_nights': nights,
        'transport_mode': transport_mode,
        'transport_class': transport_class,
        'target_travel_period': target_travel_period,
        'calculation_methodology': calculation_methodology,
        'confidence_level': confidence_level,
        'data_status': data_status,
        'date_checked': date_checked,
        'limitations': limitations or None,
        'source_urls': source_urls or None,
        **costs,
        'estimated_total_budget_inr': total.quantize(Decimal('0.01')),
    }
    return data, errors


@admin_required
def manage_budgets():
    try:
        dest_filter_raw = (request.args.get('destination_id') or '').strip()
        dest_filter = int(dest_filter_raw) if (dest_filter_raw and dest_filter_raw.isascii() and dest_filter_raw.isdigit()) else None
        params = []
        where_sql = ""
        if dest_filter:
            where_sql = "WHERE b.destination_id = %s"
            params.append(dest_filter)

        budgets = fetch_all(f"""
            SELECT b.*, c.place_name, c.state_ut, c.serial_no
            FROM budget_estimates b
            INNER JOIN destination_core c ON b.destination_id = c.destination_id
            {where_sql}
            ORDER BY c.serial_no ASC, b.destination_id ASC, b.starting_city ASC
        """, params)
        destinations = fetch_all(
            "SELECT serial_no, destination_id, place_name, state_ut FROM destination_core WHERE is_active = 1 ORDER BY serial_no ASC, destination_id ASC"
        )
        return render_template(
            'admin/budgets_manage.html',
            budgets=budgets,
            destinations=destinations,
            selected_dest_id=dest_filter,
        )
    except DatabaseConnectionError:
        current_app.logger.error("Admin manage_budgets DB unavailable")
        return render_template('errors/db_unavailable.html'), 503


@admin_required
def budget_create():
    try:
        destinations = fetch_all(
            "SELECT serial_no, destination_id, place_name, state_ut FROM destination_core WHERE is_active = 1 ORDER BY serial_no ASC, destination_id ASC"
        )
        if request.method == 'POST':
            data, errors = _parse_budget_form(require_dest=True)
            if not errors:
                dest_exists = fetch_one(
                    "SELECT destination_id FROM destination_core WHERE destination_id = %s AND is_active = 1",
                    (data['destination_id'],),
                )
                if not dest_exists:
                    errors.append("Selected destination does not exist or is archived.")
                else:
                    dup = fetch_one(
                        "SELECT budget_id FROM budget_estimates WHERE destination_id = %s AND starting_city = %s",
                        (data['destination_id'], data['starting_city']),
                    )
                    if dup:
                        errors.append(f"A budget estimate from '{data['starting_city']}' already exists for that destination.")
            if errors:
                flash(errors[0], "error")
                return render_template('admin/budget_form.html', budget=request.form, destinations=destinations, is_edit=False, cost_fields=_BUDGET_COST_FIELDS), 400

            execute_query("""
                INSERT INTO budget_estimates (
                    destination_id, starting_city, trip_duration_days, accommodation_nights,
                    transport_mode, transport_class, target_travel_period,
                    long_distance_round_trip_cost_inr, onward_transport_cost_inr,
                    local_transport_cost_inr, accommodation_cost_inr, food_and_water_cost_inr,
                    entry_and_mandatory_fees_inr, other_essential_cost_inr, contingency_cost_inr,
                    estimated_total_budget_inr, calculation_methodology, confidence_level,
                    date_checked, data_status, limitations, source_urls
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s
                )
            """, (
                data['destination_id'], data['starting_city'], data['trip_duration_days'], data['accommodation_nights'],
                data['transport_mode'], data['transport_class'], data['target_travel_period'],
                data['long_distance_round_trip_cost_inr'], data['onward_transport_cost_inr'],
                data['local_transport_cost_inr'], data['accommodation_cost_inr'], data['food_and_water_cost_inr'],
                data['entry_and_mandatory_fees_inr'], data['other_essential_cost_inr'], data['contingency_cost_inr'],
                data['estimated_total_budget_inr'], data['calculation_methodology'], data['confidence_level'],
                data['date_checked'], data['data_status'], data['limitations'], data['source_urls'],
            ))
            current_app.logger.info("Admin created budget estimate dest_id=%s city=%s total=%s", data['destination_id'], data['starting_city'], data['estimated_total_budget_inr'])
            flash(f"Budget estimate created (computed total: ₹{data['estimated_total_budget_inr']:,.2f}).", "success")
            return redirect(url_for('manage_budgets', destination_id=data['destination_id']))

        return render_template('admin/budget_form.html', budget=None, destinations=destinations, is_edit=False, cost_fields=_BUDGET_COST_FIELDS)
    except DatabaseConnectionError:
        current_app.logger.error("Admin budget_create DB unavailable")
        return render_template('errors/db_unavailable.html'), 503


@admin_required
def budget_edit(budget_id):
    try:
        existing = fetch_one("""
            SELECT b.*, c.place_name, c.state_ut
            FROM budget_estimates b
            INNER JOIN destination_core c ON b.destination_id = c.destination_id
            WHERE b.budget_id = %s
        """, (budget_id,))
        if not existing:
            abort(404)

        if request.method == 'POST':
            data, errors = _parse_budget_form(require_dest=False)
            if not errors:
                dup = fetch_one(
                    "SELECT budget_id FROM budget_estimates WHERE destination_id = %s AND starting_city = %s AND budget_id <> %s",
                    (existing['destination_id'], data['starting_city'], budget_id),
                )
                if dup:
                    errors.append(f"Another estimate from '{data['starting_city']}' already exists for this destination.")
            if errors:
                form_data = dict(existing)
                form_data.update(request.form)
                flash(errors[0], "error")
                return render_template('admin/budget_form.html', budget=form_data, destinations=[], is_edit=True, cost_fields=_BUDGET_COST_FIELDS), 400

            execute_query("""
                UPDATE budget_estimates
                SET starting_city = %s, trip_duration_days = %s, accommodation_nights = %s,
                    transport_mode = %s, transport_class = %s, target_travel_period = %s,
                    long_distance_round_trip_cost_inr = %s, onward_transport_cost_inr = %s,
                    local_transport_cost_inr = %s, accommodation_cost_inr = %s, food_and_water_cost_inr = %s,
                    entry_and_mandatory_fees_inr = %s, other_essential_cost_inr = %s, contingency_cost_inr = %s,
                    estimated_total_budget_inr = %s, calculation_methodology = %s, confidence_level = %s,
                    date_checked = %s, data_status = %s, limitations = %s, source_urls = %s
                WHERE budget_id = %s
            """, (
                data['starting_city'], data['trip_duration_days'], data['accommodation_nights'],
                data['transport_mode'], data['transport_class'], data['target_travel_period'],
                data['long_distance_round_trip_cost_inr'], data['onward_transport_cost_inr'],
                data['local_transport_cost_inr'], data['accommodation_cost_inr'], data['food_and_water_cost_inr'],
                data['entry_and_mandatory_fees_inr'], data['other_essential_cost_inr'], data['contingency_cost_inr'],
                data['estimated_total_budget_inr'], data['calculation_methodology'], data['confidence_level'],
                data['date_checked'], data['data_status'], data['limitations'], data['source_urls'],
                budget_id,
            ))
            current_app.logger.info("Admin updated budget_id=%s total=%s", budget_id, data['estimated_total_budget_inr'])
            flash(f"Budget estimate updated (computed total: ₹{data['estimated_total_budget_inr']:,.2f}).", "success")
            return redirect(url_for('manage_budgets', destination_id=existing['destination_id']))

        return render_template('admin/budget_form.html', budget=existing, destinations=[], is_edit=True, cost_fields=_BUDGET_COST_FIELDS)
    except DatabaseConnectionError:
        current_app.logger.error("Admin budget_edit DB unavailable")
        return render_template('errors/db_unavailable.html'), 503


@admin_required
def budget_delete(budget_id):
    try:
        existing = fetch_one("SELECT budget_id, starting_city, destination_id FROM budget_estimates WHERE budget_id = %s", (budget_id,))
        if not existing:
            abort(404)
        execute_query("DELETE FROM budget_estimates WHERE budget_id = %s", (budget_id,))
        current_app.logger.info("Admin deleted budget_id=%s", budget_id)
        flash(f"Deleted budget estimate for destination #{existing['destination_id']} ({existing['starting_city']}).", "success")
        return redirect(url_for('manage_budgets', destination_id=existing['destination_id']))
    except DatabaseConnectionError:
        current_app.logger.error("Admin budget_delete DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
