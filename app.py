"""
app.py - Main Flask Application for YatraSetu
An Indian Destination Explorer and Trip Planner
College DBMS Individual Academic Project
"""

import os
import math
import json
import time
import secrets
import hmac
import threading
from functools import wraps
from urllib.parse import urlparse
from werkzeug.security import check_password_hash
from flask import Flask, render_template, request, redirect, url_for, flash, abort, session
from config import Config
from db import (
    get_db_cursor, fetch_all, fetch_one, execute_query,
    DatabaseConnectionError, DatabaseQueryError, check_db_connection
)

app = Flask(__name__)
app.config.from_object(Config)


ALLOWED_CATEGORIES = [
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
]


# ----------------------------------------------------------------------------
# CSRF Protection Helpers
# ----------------------------------------------------------------------------
def generate_csrf_token():
    """Generates or retrieves the session-bound CSRF token."""
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(32)
    return session['_csrf_token']

app.jinja_env.globals['csrf_token'] = generate_csrf_token


@app.before_request
def csrf_protect():
    """Validates CSRF token on state-changing HTTP methods."""
    if app.config.get('WTF_CSRF_ENABLED') is False or app.config.get('TESTING_CSRF_DISABLE'):
        return
    if request.method in ('POST', 'PUT', 'DELETE', 'PATCH'):
        if request.endpoint and 'static' in request.endpoint:
            return
        token = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token')
        session_token = session.get('_csrf_token')
        if not token or not session_token or not hmac.compare_digest(str(token), str(session_token)):
            app.logger.warning("CSRF validation failed for %s %s", request.method, request.path)
            abort(400, description="Invalid or missing CSRF security token. Please refresh the page and try again.")


# ----------------------------------------------------------------------------
# Admin Authentication & Authorization Helpers
# ----------------------------------------------------------------------------
# Process-local in-memory rate limiter for failed admin login attempts
# (Protects single-process deployments; does not share state across distributed workers.)
_LOGIN_ATTEMPTS = {}
_LOGIN_LOCK = threading.Lock()
_MAX_LOGIN_ATTEMPTS = 5
_LOGIN_WINDOW_SECONDS = 300


def _check_rate_limit(client_ip):
    """Returns True if client_ip is within allowed login attempt limits."""
    now = time.time()
    with _LOGIN_LOCK:
        attempts = [t for t in _LOGIN_ATTEMPTS.get(client_ip, []) if now - t < _LOGIN_WINDOW_SECONDS]
        _LOGIN_ATTEMPTS[client_ip] = attempts
        return len(attempts) < _MAX_LOGIN_ATTEMPTS


def _record_failed_attempt(client_ip):
    """Records a failed login timestamp for the client IP in local process memory."""
    now = time.time()
    with _LOGIN_LOCK:
        attempts = [t for t in _LOGIN_ATTEMPTS.get(client_ip, []) if now - t < _LOGIN_WINDOW_SECONDS]
        attempts.append(now)
        _LOGIN_ATTEMPTS[client_ip] = attempts


def _clear_failed_attempts(client_ip):
    """Clears failed login history for client_ip after successful authentication."""
    with _LOGIN_LOCK:
        _LOGIN_ATTEMPTS.pop(client_ip, None)


def is_admin_configured():
    """Returns True only when both ADMIN_USERNAME and ADMIN_PASSWORD_HASH are non-empty."""
    username = (app.config.get('ADMIN_USERNAME') or '').strip()
    pw_hash = (app.config.get('ADMIN_PASSWORD_HASH') or '').strip()
    return bool(username and pw_hash)


def is_safe_redirect_url(target):
    """
    Validates that a redirect target is a safe internal path on this origin.
    Rejects external schemes, netlocs, protocol-relative '//', backslashes, and control chars.
    """
    if not target or not isinstance(target, str):
        return False
    cleaned = target.strip()
    if any(ch in cleaned for ch in ('\\', '\r', '\n', '\x00')):
        return False
    if not cleaned.startswith('/') or cleaned.startswith('//'):
        return False
    parsed = urlparse(cleaned)
    if parsed.scheme or parsed.netloc:
        return False
    return True


def role_required(*allowed_roles):
    """
    Modular authorization decorator enforcing server-side authentication and role membership.
    - Unauthenticated GET/HEAD requests redirect to admin_login with safe 'next' path.
    - Unauthenticated state-changing requests (POST/PUT/DELETE/PATCH) fail closed with HTTP 401.
    - Authenticated sessions lacking the required role receive HTTP 403.
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if not session.get('is_admin'):
                app.logger.warning(
                    "Unauthorized administrative access attempt to %s %s from %s",
                    request.method, request.path, request.remote_addr
                )
                if request.method in ('GET', 'HEAD'):
                    flash("Please sign in as an administrator to access destination management.", "error")
                    next_target = request.path if is_safe_redirect_url(request.path) else ''
                    return redirect(url_for('admin_login', next=next_target) if next_target else url_for('admin_login'))
                abort(401)

            current_role = session.get('admin_role', '')
            if allowed_roles and current_role not in allowed_roles:
                app.logger.warning(
                    "Forbidden administrative access for user '%s' (role='%s') on %s",
                    session.get('admin_username', ''), current_role, request.path
                )
                abort(403)
            return view_func(*args, **kwargs)
        return wrapped
    return decorator


def admin_required(view_func):
    """Decorator requiring an authenticated administrator session ('admin' role)."""
    return role_required('admin')(view_func)


@app.context_processor
def inject_admin_context():
    """Exposes safe session authentication state (never credentials) to templates."""
    return {
        'is_admin': bool(session.get('is_admin')),
        'admin_username': session.get('admin_username', '') if session.get('is_admin') else '',
        'admin_role': session.get('admin_role', '') if session.get('is_admin') else '',
        'admin_configured': is_admin_configured(),
        'allowed_categories': ALLOWED_CATEGORIES,
    }


# ----------------------------------------------------------------------------
# Template Filters & Helpers
# ----------------------------------------------------------------------------
@app.template_filter('split_urls')
def split_urls(url_string):
    """Splits a pipe-separated (|) or semicolon-separated (;) URL string into clean, non-empty URLs."""
    if not url_string:
        return []
    return [u.strip() for u in str(url_string).replace(';', '|').split('|') if u.strip()]


@app.template_filter('format_location')
def format_location(dest_or_locality, district=None, state=None, append_district=False):
    """
    Formats a clean location string avoiding repetitive locality/district/state labels.
    Handles both destination objects/dicts and raw string arguments.
    """
    if hasattr(dest_or_locality, 'get'):
        locality = dest_or_locality.get('locality_city', '')
        district = dest_or_locality.get('district', '')
        state = dest_or_locality.get('state_ut', '')
    else:
        locality = str(dest_or_locality or '')
        district = str(district or '')
        state = str(state or '')

    locality = locality.strip()
    district = district.strip()
    state = state.strip()

    parts = []
    if locality:
        parts.append(locality)

    if district:
        dist_lower = district.lower()
        loc_lower = locality.lower()
        if dist_lower != loc_lower and dist_lower not in loc_lower:
            formatted_dist = district
            if append_district and 'district' not in dist_lower:
                formatted_dist = f"{district} District"
            parts.append(formatted_dist)

    current_text = ", ".join(parts)

    if state:
        state_lower = state.lower()
        if state_lower not in current_text.lower():
            parts.append(state)

    return ", ".join(parts)


_IMAGE_METADATA_CACHE = None


def reset_image_metadata_cache():
    """Clears the in-memory image metadata cache (useful after metadata updates or in tests)."""
    global _IMAGE_METADATA_CACHE
    _IMAGE_METADATA_CACHE = None


@app.template_filter('destination_image')
def get_destination_image(destination_id):
    """
    Returns image metadata dictionary if image exists on disk locally,
    or None if no matching image exists.
    """
    global _IMAGE_METADATA_CACHE
    if _IMAGE_METADATA_CACHE is None:
        _IMAGE_METADATA_CACHE = {}
        json_path = os.path.join(app.root_path, 'static', 'images', 'destinations', 'image_metadata.json')
        if os.path.exists(json_path):
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    for item in json.load(f):
                        _IMAGE_METADATA_CACHE[item['destination_id']] = item
            except Exception as e:
                app.logger.warning("Could not read image_metadata.json: %s", e)

    try:
        d_id = int(destination_id)
    except (ValueError, TypeError):
        return None

    meta = _IMAGE_METADATA_CACHE.get(d_id)
    if meta and meta.get('filename'):
        rel_path = f"images/destinations/{meta['filename']}"
        full_path = os.path.join(app.root_path, 'static', 'images', 'destinations', meta['filename'])
        if os.path.exists(full_path):
            res = dict(meta)
            res['path'] = rel_path
            return res
    return None

app.jinja_env.globals['get_destination_image'] = get_destination_image


def is_valid_http_url(url_str):
    """
    Validates that a URL string has http or https scheme and a valid network domain.
    Used for safe external tourism and supporting documentation links.
    """
    if not url_str or not isinstance(url_str, str):
        return False
    try:
        parsed = urlparse(url_str.strip())
        return parsed.scheme in ('http', 'https') and bool(parsed.netloc)
    except Exception:
        return False


@app.template_filter('category_badge')
def category_badge(category):
    """
    Maps a category string (including compound categories like Wildlife/Nature or Beach/Coastal)
    to the appropriate CSS badge class defined in style.css.
    Falls back gracefully to badge-default for unknown categories.
    """
    if not category:
        return 'badge-default'
    cat_lower = str(category).lower()
    if 'heritage' in cat_lower:
        return 'badge-heritage'
    if 'religio' in cat_lower or 'pilgrim' in cat_lower:
        return 'badge-religious'
    if 'wildlife' in cat_lower:
        return 'badge-wildlife'
    if 'beach' in cat_lower or 'coastal' in cat_lower:
        return 'badge-beach'
    if 'nature' in cat_lower:
        return 'badge-nature'
    if 'cultur' in cat_lower:
        return 'badge-cultural'
    return 'badge-default'

app.jinja_env.globals['category_badge'] = category_badge


# ----------------------------------------------------------------------------
# Error Handlers
# ----------------------------------------------------------------------------
@app.errorhandler(DatabaseConnectionError)
def handle_db_connection_error(error):
    return render_template('errors/db_unavailable.html', db_message=str(error)), 503


@app.errorhandler(400)
def handle_bad_request(error):
    desc = getattr(error, 'description', 'Invalid or missing CSRF security token. Please refresh the page and try again.')
    return render_template('errors/400.html', error_message=str(desc)), 400


@app.errorhandler(401)
def handle_unauthorized(error):
    return render_template('errors/401.html'), 401


@app.errorhandler(403)
def handle_forbidden(error):
    return render_template('errors/403.html'), 403


@app.errorhandler(404)
def handle_not_found(error):
    return render_template('errors/404.html'), 404


@app.errorhandler(500)
def handle_internal_error(error):
    return render_template('errors/500.html', error_message="Internal Server Error"), 500


# ----------------------------------------------------------------------------
# 1. Home Page
# ----------------------------------------------------------------------------
@app.route('/')
def home():
    try:
        connected, msg = check_db_connection()
        if not connected:
            raise DatabaseConnectionError(msg)

        stats = {
            'total_destinations': fetch_one("SELECT COUNT(*) AS c FROM destination_core")['c'],
            'total_states': fetch_one("SELECT COUNT(DISTINCT state_ut) AS c FROM destination_core")['c'],
            'total_categories': fetch_one("SELECT COUNT(DISTINCT category) AS c FROM destination_core")['c'],
            'total_budgets': fetch_one("SELECT COUNT(*) AS c FROM budget_estimates")['c']
        }

        highlights = fetch_all("""
            SELECT c.destination_id, c.place_name, c.locality_city, c.state_ut, c.category,
                   d.description
            FROM destination_core c
            LEFT JOIN destination_details d ON c.destination_id = d.destination_id
            ORDER BY c.destination_id ASC
            LIMIT 6
        """)

        discoveries = fetch_all("""
            SELECT c.destination_id, c.place_name, c.locality_city, c.state_ut, c.category,
                   d.best_time_to_visit, d.description
            FROM destination_core c
            LEFT JOIN destination_details d ON c.destination_id = d.destination_id
            ORDER BY c.destination_id DESC
            LIMIT 3
        """)

        return render_template('index.html', stats=stats, highlights=highlights, discoveries=discoveries)

    except DatabaseConnectionError as e:
        return render_template('errors/db_unavailable.html', db_message=str(e)), 503


# ----------------------------------------------------------------------------
# 2. Destination Explorer
# ----------------------------------------------------------------------------
@app.route('/destinations')
def destination_list():
    try:
        search_query = request.args.get('q', '').strip()
        selected_state = request.args.get('state', '').strip()
        selected_category = request.args.get('category', '').strip()
        try:
            page = int(request.args.get('page', 1))
            if page < 1:
                page = 1
        except (ValueError, TypeError):
            page = 1
        per_page = 9

        states = [row['state_ut'] for row in fetch_all(
            "SELECT DISTINCT state_ut FROM destination_core ORDER BY state_ut ASC"
        )]
        categories = [row['category'] for row in fetch_all(
            "SELECT DISTINCT category FROM destination_core ORDER BY category ASC"
        )]

        where_clauses = []
        params = []

        if search_query:
            where_clauses.append("(c.place_name LIKE %s OR c.locality_city LIKE %s OR c.state_ut LIKE %s)")
            params.extend([f"%{search_query}%", f"%{search_query}%", f"%{search_query}%"])

        if selected_state:
            where_clauses.append("c.state_ut = %s")
            params.append(selected_state)

        if selected_category:
            where_clauses.append("c.category = %s")
            params.append(selected_category)

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        count_query = f"SELECT COUNT(*) AS total FROM destination_core c {where_sql}"
        total_matches = fetch_one(count_query, params)['total']
        total_pages = max(1, math.ceil(total_matches / per_page))

        if page > total_pages:
            page = total_pages
        offset = (page - 1) * per_page

        dest_query = f"""
            SELECT c.destination_id, c.place_name, c.locality_city, c.district, c.state_ut, c.category,
                   d.description
            FROM destination_core c
            LEFT JOIN destination_details d ON c.destination_id = d.destination_id
            {where_sql}
            ORDER BY c.place_name ASC
            LIMIT %s OFFSET %s
        """
        dest_params = params + [per_page, offset]
        destinations = fetch_all(dest_query, dest_params)

        names_rows = fetch_all("SELECT DISTINCT place_name FROM destination_core ORDER BY place_name ASC")
        place_names = [row['place_name'] for row in names_rows if isinstance(row, dict) and 'place_name' in row]

        return render_template(
            'destinations/list.html',
            destinations=destinations,
            states=states,
            categories=categories,
            search_query=search_query,
            selected_state=selected_state,
            selected_category=selected_category,
            current_page=page,
            total_pages=total_pages,
            total_matches=total_matches,
            place_names=place_names
        )

    except DatabaseConnectionError as e:
        return render_template('errors/db_unavailable.html', db_message=str(e)), 503


# ----------------------------------------------------------------------------
# 3. Destination Detail Page
# ----------------------------------------------------------------------------
@app.route('/destinations/<int:destination_id>')
def destination_detail(destination_id):
    try:
        destination = fetch_one("""
            SELECT c.destination_id, c.place_name, c.locality_city, c.district, c.state_ut, c.category,
                   d.description, d.best_time_to_visit, d.how_to_reach, d.major_attractions,
                   d.entry_fee_text, d.opening_hours_text, d.primary_official_source_url,
                   d.supporting_source_urls, d.local_languages
            FROM destination_core c
            LEFT JOIN destination_details d ON c.destination_id = d.destination_id
            WHERE c.destination_id = %s
        """, (destination_id,))

        if not destination:
            abort(404)

        trips = fetch_all("SELECT trip_id, trip_name, starting_city FROM trip_plans ORDER BY trip_name ASC")

        return render_template('destinations/detail.html', destination=destination, trips=trips)

    except DatabaseConnectionError as e:
        return render_template('errors/db_unavailable.html', db_message=str(e)), 503


# ----------------------------------------------------------------------------
# 4. Budget Comparison
# ----------------------------------------------------------------------------
@app.route('/budgets')
def budget_compare():
    try:
        dest_id = request.args.get('destination_id')
        destinations = fetch_all(
            "SELECT destination_id, place_name, locality_city, state_ut, category "
            "FROM destination_core ORDER BY place_name ASC"
        )

        selected_dest = None
        estimates = []

        if dest_id and dest_id.isdigit():
            dest_id = int(dest_id)
            selected_dest = fetch_one("SELECT * FROM destination_core WHERE destination_id = %s", (dest_id,))
            if selected_dest:
                estimates = fetch_all("""
                    SELECT * FROM budget_estimates
                    WHERE destination_id = %s
                    ORDER BY estimated_total_budget_inr ASC
                """, (dest_id,))

        max_budget = max((float(e['estimated_total_budget_inr']) for e in estimates), default=0.0)

        return render_template(
            'budgets/compare.html',
            destinations=destinations,
            selected_dest=selected_dest,
            estimates=estimates,
            max_budget=max_budget
        )

    except DatabaseConnectionError as e:
        return render_template('errors/db_unavailable.html', db_message=str(e)), 503


# ----------------------------------------------------------------------------
# 5. Trip Planner (Public Scope Preserved - No User Ownership in 5-Table Schema)
# ----------------------------------------------------------------------------
@app.route('/trips')
def trip_list():
    try:
        trips = fetch_all("""
            SELECT t.trip_id, t.trip_name, t.starting_city, t.planned_duration_days, t.notes,
                   t.created_at, COUNT(s.stop_id) AS total_stops,
                   COALESCE(SUM(s.planned_days), 0) AS total_allocated_days
            FROM trip_plans t
            LEFT JOIN trip_plan_destinations s ON t.trip_id = s.trip_id
            GROUP BY t.trip_id, t.trip_name, t.starting_city, t.planned_duration_days, t.notes, t.created_at
            ORDER BY t.created_at DESC
        """)

        city_rows = fetch_all("SELECT DISTINCT starting_city FROM budget_estimates ORDER BY starting_city ASC")
        starting_cities = [r['starting_city'] for r in city_rows]

        return render_template('trips/list.html', trips=trips, starting_cities=starting_cities)

    except DatabaseConnectionError as e:
        return render_template('errors/db_unavailable.html', db_message=str(e)), 503


@app.route('/trips/create', methods=['POST'])
def trip_create():
    try:
        trip_name = request.form.get('trip_name', '').strip()
        starting_city = request.form.get('starting_city', '').strip()
        planned_duration_raw = request.form.get('planned_duration_days', '1').strip()
        notes = request.form.get('notes', '').strip()

        if not trip_name or not starting_city:
            flash("Trip name and starting city are required.", "error")
            return redirect(url_for('trip_list'))

        try:
            days = int(planned_duration_raw)
            if days < 1 or days > 90:
                flash("Planned trip duration must be between 1 and 90 days.", "error")
                return redirect(url_for('trip_list'))
        except (ValueError, TypeError):
            flash("Planned duration must be a valid number of days (1-90).", "error")
            return redirect(url_for('trip_list'))

        trip_id = execute_query("""
            INSERT INTO trip_plans (trip_name, starting_city, planned_duration_days, notes)
            VALUES (%s, %s, %s, %s)
        """, (trip_name, starting_city, days, notes if notes else None))

        flash(f"Trip plan '{trip_name}' created successfully!", "success")
        return redirect(url_for('trip_detail', trip_id=trip_id))

    except Exception as e:
        app.logger.error("Error creating trip plan: %s", e, exc_info=True)
        flash("An unexpected error occurred while creating the trip plan. Please try again.", "error")
        return redirect(url_for('trip_list'))


@app.route('/trips/<int:trip_id>')
def trip_detail(trip_id):
    try:
        trip = fetch_one("SELECT * FROM trip_plans WHERE trip_id = %s", (trip_id,))
        if not trip:
            abort(404)

        stops = fetch_all("""
            SELECT s.stop_id, s.trip_id, s.destination_id, s.visit_order, s.planned_days, s.stop_notes,
                   c.place_name, c.locality_city, c.state_ut, c.category
            FROM trip_plan_destinations s
            INNER JOIN destination_core c ON s.destination_id = c.destination_id
            WHERE s.trip_id = %s
            ORDER BY s.visit_order ASC
        """, (trip_id,))

        all_destinations = fetch_all("SELECT destination_id, place_name, state_ut FROM destination_core ORDER BY place_name ASC")

        return render_template('trips/detail.html', trip=trip, stops=stops, all_destinations=all_destinations)

    except DatabaseConnectionError as e:
        return render_template('errors/db_unavailable.html', db_message=str(e)), 503


@app.route('/trips/<int:trip_id>/edit', methods=['GET', 'POST'])
def trip_edit(trip_id):
    try:
        trip = fetch_one("SELECT * FROM trip_plans WHERE trip_id = %s", (trip_id,))
        if not trip:
            abort(404)

        if request.method == 'POST':
            trip_name = request.form.get('trip_name', '').strip()
            starting_city = request.form.get('starting_city', '').strip()
            planned_duration_raw = request.form.get('planned_duration_days', '1').strip()
            notes = request.form.get('notes', '').strip()

            if not trip_name or not starting_city:
                flash("Trip name and starting city are required.", "error")
                return redirect(url_for('trip_edit', trip_id=trip_id))

            try:
                days = int(planned_duration_raw)
                if days < 1 or days > 90:
                    flash("Planned trip duration must be between 1 and 90 days.", "error")
                    return redirect(url_for('trip_edit', trip_id=trip_id))
            except (ValueError, TypeError):
                flash("Planned duration must be a valid number of days (1-90).", "error")
                return redirect(url_for('trip_edit', trip_id=trip_id))

            execute_query("""
                UPDATE trip_plans
                SET trip_name = %s, starting_city = %s, planned_duration_days = %s, notes = %s
                WHERE trip_id = %s
            """, (trip_name, starting_city, days, notes if notes else None, trip_id))

            flash("Trip plan details updated.", "success")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        city_rows = fetch_all("SELECT DISTINCT starting_city FROM budget_estimates ORDER BY starting_city ASC")
        starting_cities = [r['starting_city'] for r in city_rows]

        return render_template('trips/edit.html', trip=trip, starting_cities=starting_cities)

    except DatabaseConnectionError as e:
        return render_template('errors/db_unavailable.html', db_message=str(e)), 503
    except Exception as e:
        app.logger.error("Error updating trip plan %s: %s", trip_id, e, exc_info=True)
        flash("An unexpected error occurred while updating the trip plan.", "error")
        return redirect(url_for('trip_edit', trip_id=trip_id))


@app.route('/trips/<int:trip_id>/delete', methods=['POST'])
def trip_delete(trip_id):
    try:
        trip = fetch_one("SELECT trip_name FROM trip_plans WHERE trip_id = %s", (trip_id,))
        if trip:
            execute_query("DELETE FROM trip_plans WHERE trip_id = %s", (trip_id,))
            flash(f"Trip plan '{trip['trip_name']}' was successfully deleted.", "success")
        else:
            flash("Trip plan not found or already deleted.", "error")
        return redirect(url_for('trip_list'))
    except Exception as e:
        app.logger.error("Error deleting trip %s: %s", trip_id, e, exc_info=True)
        flash("An error occurred while deleting the trip plan.", "error")
        return redirect(url_for('trip_list'))


@app.route('/trips/<int:trip_id>/stops/add', methods=['POST'])
def trip_add_stop(trip_id):
    try:
        trip = fetch_one("SELECT trip_id FROM trip_plans WHERE trip_id = %s", (trip_id,))
        if not trip:
            abort(404)

        dest_id_raw = request.form.get('destination_id', '').strip()
        planned_days_raw = request.form.get('planned_days', '1').strip()
        stop_notes = request.form.get('stop_notes', '').strip()

        try:
            dest_id = int(dest_id_raw)
            dest = fetch_one("SELECT destination_id FROM destination_core WHERE destination_id = %s", (dest_id,))
            if not dest:
                flash("Selected destination does not exist.", "error")
                return redirect(url_for('trip_detail', trip_id=trip_id))
        except (ValueError, TypeError):
            flash("Invalid destination selected.", "error")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        try:
            planned_days = int(planned_days_raw)
            if planned_days < 1 or planned_days > 30:
                flash("Stop duration must be between 1 and 30 days.", "error")
                return redirect(url_for('trip_detail', trip_id=trip_id))
        except (ValueError, TypeError):
            flash("Planned stop duration must be a valid number between 1 and 30 days.", "error")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        # Atomic lock on parent trip row prevents race conditions on visit_order
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("SELECT trip_id FROM trip_plans WHERE trip_id = %s FOR UPDATE", (trip_id,))
            if not cursor.fetchone():
                abort(404)
            cursor.execute(
                "SELECT COALESCE(MAX(visit_order), 0) + 1 AS next_order "
                "FROM trip_plan_destinations WHERE trip_id = %s",
                (trip_id,)
            )
            next_order = cursor.fetchone()['next_order']
            cursor.execute("""
                INSERT INTO trip_plan_destinations (trip_id, destination_id, visit_order, planned_days, stop_notes)
                VALUES (%s, %s, %s, %s, %s)
            """, (trip_id, dest_id, next_order, planned_days, stop_notes if stop_notes else None))

        flash("Destination stop added to itinerary.", "success")
        return redirect(url_for('trip_detail', trip_id=trip_id))

    except Exception as e:
        app.logger.error("Error adding stop to trip %s: %s", trip_id, e, exc_info=True)
        flash("An error occurred while adding the destination stop.", "error")
        return redirect(url_for('trip_detail', trip_id=trip_id))


@app.route('/trips/<int:trip_id>/stops/<int:stop_id>/update', methods=['POST'])
def trip_update_stop(trip_id, stop_id):
    try:
        trip = fetch_one("SELECT trip_id FROM trip_plans WHERE trip_id = %s", (trip_id,))
        if not trip:
            abort(404)

        stop = fetch_one("SELECT stop_id, visit_order FROM trip_plan_destinations WHERE stop_id = %s AND trip_id = %s", (stop_id, trip_id))
        if not stop:
            flash("Stop record not found.", "error")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        planned_days_raw = request.form.get('planned_days', '1').strip()
        stop_notes = request.form.get('stop_notes', '').strip()

        try:
            planned_days = int(planned_days_raw)
            if planned_days < 1 or planned_days > 30:
                flash("Stop duration must be between 1 and 30 days.", "error")
                return redirect(url_for('trip_detail', trip_id=trip_id))
        except (ValueError, TypeError):
            flash("Planned stop duration must be a valid number between 1 and 30 days.", "error")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        execute_query("""
            UPDATE trip_plan_destinations
            SET planned_days = %s, stop_notes = %s
            WHERE stop_id = %s AND trip_id = %s
        """, (planned_days, stop_notes if stop_notes else None, stop_id, trip_id))

        flash(f"Stop #{stop['visit_order']} details updated successfully.", "success")
        return redirect(url_for('trip_detail', trip_id=trip_id))

    except Exception as e:
        app.logger.error("Error updating stop %s in trip %s: %s", stop_id, trip_id, e, exc_info=True)
        flash("An error occurred while updating the stop details.", "error")
        return redirect(url_for('trip_detail', trip_id=trip_id))


@app.route('/destinations/<int:destination_id>/add-to-trip', methods=['POST'])
def trip_add_stop_from_dest(destination_id):
    try:
        dest = fetch_one("SELECT destination_id FROM destination_core WHERE destination_id = %s", (destination_id,))
        if not dest:
            abort(404)

        trip_id_raw = request.form.get('trip_id', '').strip()
        planned_days_raw = request.form.get('planned_days', '1').strip()

        try:
            trip_id = int(trip_id_raw)
            trip = fetch_one("SELECT trip_id FROM trip_plans WHERE trip_id = %s", (trip_id,))
            if not trip:
                flash("Selected trip plan does not exist.", "error")
                return redirect(url_for('destination_detail', destination_id=destination_id))
        except (ValueError, TypeError):
            flash("Invalid trip plan selected.", "error")
            return redirect(url_for('destination_detail', destination_id=destination_id))

        try:
            planned_days = int(planned_days_raw)
            if planned_days < 1 or planned_days > 30:
                flash("Stop duration must be between 1 and 30 days.", "error")
                return redirect(url_for('destination_detail', destination_id=destination_id))
        except (ValueError, TypeError):
            flash("Stop duration must be a valid number between 1 and 30 days.", "error")
            return redirect(url_for('destination_detail', destination_id=destination_id))

        with get_db_cursor(commit=True) as cursor:
            cursor.execute("SELECT trip_id FROM trip_plans WHERE trip_id = %s FOR UPDATE", (trip_id,))
            if not cursor.fetchone():
                flash("Selected trip plan does not exist.", "error")
                return redirect(url_for('destination_detail', destination_id=destination_id))
            cursor.execute(
                "SELECT COALESCE(MAX(visit_order), 0) + 1 AS next_order "
                "FROM trip_plan_destinations WHERE trip_id = %s",
                (trip_id,)
            )
            next_order = cursor.fetchone()['next_order']
            cursor.execute("""
                INSERT INTO trip_plan_destinations (trip_id, destination_id, visit_order, planned_days, stop_notes)
                VALUES (%s, %s, %s, %s, %s)
            """, (trip_id, destination_id, next_order, planned_days, None))

        flash("Destination added to your selected itinerary!", "success")
        return redirect(url_for('trip_detail', trip_id=trip_id))

    except Exception as e:
        app.logger.error("Error adding stop from destination %s: %s", destination_id, e, exc_info=True)
        flash("An error occurred while adding destination to the trip plan.", "error")
        return redirect(url_for('destination_detail', destination_id=destination_id))


@app.route('/trips/<int:trip_id>/stops/<int:stop_id>/delete', methods=['POST'])
def trip_delete_stop(trip_id, stop_id):
    try:
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("SELECT trip_id FROM trip_plans WHERE trip_id = %s FOR UPDATE", (trip_id,))
            cursor.execute("DELETE FROM trip_plan_destinations WHERE stop_id = %s AND trip_id = %s", (stop_id, trip_id))

            cursor.execute("SELECT stop_id FROM trip_plan_destinations WHERE trip_id = %s ORDER BY visit_order ASC", (trip_id,))
            remaining = cursor.fetchall()
            # Two-phase re-sequence avoids transient uq_trip_visit_order collisions
            for idx, r in enumerate(remaining, start=1):
                cursor.execute("UPDATE trip_plan_destinations SET visit_order = %s WHERE stop_id = %s", (-idx, r['stop_id']))
            for idx, r in enumerate(remaining, start=1):
                cursor.execute("UPDATE trip_plan_destinations SET visit_order = %s WHERE stop_id = %s", (idx, r['stop_id']))

        flash("Stop removed and sequence re-numbered.", "success")
        return redirect(url_for('trip_detail', trip_id=trip_id))

    except Exception as e:
        app.logger.error("Error removing stop %s from trip %s: %s", stop_id, trip_id, e, exc_info=True)
        flash("An error occurred while removing the stop.", "error")
        return redirect(url_for('trip_detail', trip_id=trip_id))


@app.route('/trips/<int:trip_id>/stops/<int:stop_id>/move/<direction>', methods=['POST'])
def trip_move_stop(trip_id, stop_id, direction):
    try:
        if direction not in ('up', 'down'):
            flash("Invalid stop movement direction.", "error")
            return redirect(url_for('trip_detail', trip_id=trip_id))

        with get_db_cursor(commit=True) as cursor:
            cursor.execute("SELECT trip_id FROM trip_plans WHERE trip_id = %s FOR UPDATE", (trip_id,))
            cursor.execute("SELECT visit_order FROM trip_plan_destinations WHERE stop_id = %s AND trip_id = %s", (stop_id, trip_id))
            current = cursor.fetchone()
            if not current:
                flash("Stop record not found.", "error")
                return redirect(url_for('trip_detail', trip_id=trip_id))

            curr_order = current['visit_order']
            target_order = curr_order - 1 if direction == 'up' else curr_order + 1

            cursor.execute("SELECT stop_id FROM trip_plan_destinations WHERE trip_id = %s AND visit_order = %s", (trip_id, target_order))
            adjacent = cursor.fetchone()

            if adjacent:
                adj_id = adjacent['stop_id']
                cursor.execute("UPDATE trip_plan_destinations SET visit_order = 0 WHERE stop_id = %s", (stop_id,))
                cursor.execute("UPDATE trip_plan_destinations SET visit_order = %s WHERE stop_id = %s", (curr_order, adj_id))
                cursor.execute("UPDATE trip_plan_destinations SET visit_order = %s WHERE stop_id = %s", (target_order, stop_id))

        flash("Stop order updated.", "success")
        return redirect(url_for('trip_detail', trip_id=trip_id))

    except Exception as e:
        app.logger.error("Error moving stop %s in trip %s: %s", stop_id, trip_id, e, exc_info=True)
        flash("An error occurred while updating stop order.", "error")
        return redirect(url_for('trip_detail', trip_id=trip_id))


# ----------------------------------------------------------------------------
# 6. Administrator Authentication Routes
# ----------------------------------------------------------------------------
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('is_admin'):
        return redirect(url_for('manage_destinations'))

    next_param = request.form.get('next', '') if request.method == 'POST' else request.args.get('next', '')
    safe_next = next_param if is_safe_redirect_url(next_param) else ''

    if request.method == 'POST':
        client_ip = request.remote_addr or '0.0.0.0'
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        # Fail closed when environment admin credentials are missing
        if not is_admin_configured():
            app.logger.error("Admin login rejected: ADMIN_USERNAME or ADMIN_PASSWORD_HASH is not configured.")
            flash(
                "Administrator authentication is not configured on this server. "
                "Set ADMIN_USERNAME and ADMIN_PASSWORD_HASH in your environment.",
                "error"
            )
            return render_template('admin/login.html', next_url=safe_next, submitted_username=username), 503

        if not _check_rate_limit(client_ip):
            app.logger.warning("Admin login rate limit triggered from IP %s", client_ip)
            flash("Too many failed login attempts. Please wait a few minutes before trying again.", "error")
            return render_template('admin/login.html', next_url=safe_next, submitted_username=username), 429

        if not username or not password:
            flash("Both username and password are required.", "error")
            return render_template('admin/login.html', next_url=safe_next, submitted_username=username), 400

        expected_user = (app.config.get('ADMIN_USERNAME') or '').strip()
        expected_hash = (app.config.get('ADMIN_PASSWORD_HASH') or '').strip()

        user_matches = hmac.compare_digest(username, expected_user)
        try:
            pass_matches = check_password_hash(expected_hash, password)
        except Exception:
            pass_matches = False

        if user_matches and pass_matches:
            _clear_failed_attempts(client_ip)
            # Regenerate session cleanly to prevent session fixation
            session.clear()
            session['is_admin'] = True
            session['admin_role'] = 'admin'
            session['admin_username'] = expected_user
            session.permanent = True
            generate_csrf_token()

            app.logger.info("Admin login succeeded for user '%s' from IP %s", expected_user, client_ip)
            flash(f"Welcome back, {expected_user}. Administrative access granted.", "success")

            if safe_next:
                return redirect(safe_next)
            return redirect(url_for('manage_destinations'))

        _record_failed_attempt(client_ip)
        app.logger.warning("Failed admin login attempt for username '%s' from IP %s", username, client_ip)
        flash("Invalid administrator username or password.", "error")
        return render_template('admin/login.html', next_url=safe_next, submitted_username=username), 401

    return render_template('admin/login.html', next_url=safe_next, submitted_username='')


@app.route('/admin/logout', methods=['POST'])
def admin_logout():
    username = session.get('admin_username', 'admin')
    was_admin = bool(session.get('is_admin'))
    session.clear()
    generate_csrf_token()
    if was_admin:
        app.logger.info("Admin logout succeeded for user '%s'", username)
        flash("You have been signed out of the administrative workspace.", "success")
    return redirect(url_for('home'))


# ----------------------------------------------------------------------------
# 7. Protected Destination Management (Admin CRUD)
# ----------------------------------------------------------------------------
@app.route('/manage/destinations')
@admin_required
def manage_destinations():
    try:
        search_query = request.args.get('q', '').strip()
        selected_state = request.args.get('state', '').strip()
        selected_category = request.args.get('category', '').strip()

        where_clauses = []
        params = []

        if search_query:
            where_clauses.append("(c.place_name LIKE %s OR c.locality_city LIKE %s OR c.state_ut LIKE %s)")
            params.extend([f"%{search_query}%", f"%{search_query}%", f"%{search_query}%"])

        if selected_state:
            where_clauses.append("c.state_ut = %s")
            params.append(selected_state)

        if selected_category:
            where_clauses.append("c.category = %s")
            params.append(selected_category)

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        destinations = fetch_all(f"""
            SELECT c.destination_id, c.place_name, c.locality_city, c.district, c.state_ut, c.category,
                   COUNT(DISTINCT s.trip_id) AS active_trip_count,
                   COUNT(s.stop_id) AS active_trip_stops,
                   MAX(CASE WHEN d.destination_id IS NOT NULL THEN 1 ELSE 0 END) AS has_details,
                   COUNT(DISTINCT b.budget_id) AS budget_count
            FROM destination_core c
            LEFT JOIN destination_details d ON c.destination_id = d.destination_id
            LEFT JOIN budget_estimates b ON c.destination_id = b.destination_id
            LEFT JOIN trip_plan_destinations s ON c.destination_id = s.destination_id
            {where_sql}
            GROUP BY c.destination_id, c.place_name, c.locality_city, c.district, c.state_ut, c.category
            ORDER BY c.destination_id ASC
        """, params)

        states = [row['state_ut'] for row in fetch_all(
            "SELECT DISTINCT state_ut FROM destination_core ORDER BY state_ut ASC"
        )]
        categories = [row['category'] for row in fetch_all(
            "SELECT DISTINCT category FROM destination_core ORDER BY category ASC"
        )]
        category_distribution = fetch_all("""
            SELECT category, COUNT(*) AS dest_count
            FROM destination_core
            GROUP BY category
            ORDER BY dest_count DESC, category ASC
        """)

        total_destinations = fetch_one("SELECT COUNT(*) AS c FROM destination_core")['c']
        total_states = fetch_one("SELECT COUNT(DISTINCT state_ut) AS c FROM destination_core")['c']
        total_details = fetch_one("SELECT COUNT(*) AS c FROM destination_details")['c']
        total_budget_dests = fetch_one("SELECT COUNT(DISTINCT destination_id) AS c FROM budget_estimates")['c']

        all_ids_rows = fetch_all("SELECT destination_id FROM destination_core")
        images_present = sum(1 for r in all_ids_rows if get_destination_image(r['destination_id']) is not None)

        admin_stats = {
            'total_destinations': total_destinations,
            'total_states': total_states,
            'total_categories': len(category_distribution),
            'total_details': total_details,
            'total_budget_dests': total_budget_dests,
            'images_present': images_present,
        }

        return render_template(
            'destinations/manage.html',
            destinations=destinations,
            search_query=search_query,
            selected_state=selected_state,
            selected_category=selected_category,
            states=states,
            categories=categories,
            category_distribution=category_distribution,
            admin_stats=admin_stats
        )

    except DatabaseConnectionError as e:
        return render_template('errors/db_unavailable.html', db_message=str(e)), 503


@app.route('/destinations/new', methods=['GET', 'POST'])
@admin_required
def destination_create():
    try:
        if request.method == 'POST':
            place_name = request.form.get('place_name', '').strip()
            locality_city = request.form.get('locality_city', '').strip()
            district = request.form.get('district', '').strip()
            state_ut = request.form.get('state_ut', '').strip()
            category = request.form.get('category', '').strip()

            description = request.form.get('description', '').strip()
            best_time_to_visit = request.form.get('best_time_to_visit', '').strip()
            how_to_reach = request.form.get('how_to_reach', '').strip()
            major_attractions = request.form.get('major_attractions', '').strip()
            entry_fee_text = request.form.get('entry_fee_text', '').strip()
            opening_hours_text = request.form.get('opening_hours_text', '').strip()
            primary_official_source_url = request.form.get('primary_official_source_url', '').strip()
            supporting_source_urls = request.form.get('supporting_source_urls', '').strip()
            local_languages = request.form.get('local_languages', '').strip()

            required_map = {
                'place_name': place_name,
                'locality_city': locality_city,
                'district': district,
                'state_ut': state_ut,
                'category': category,
                'description': description,
                'best_time_to_visit': best_time_to_visit,
                'how_to_reach': how_to_reach,
                'major_attractions': major_attractions,
                'entry_fee_text': entry_fee_text,
                'opening_hours_text': opening_hours_text,
                'primary_official_source_url': primary_official_source_url,
                'local_languages': local_languages
            }
            if any(not val for val in required_map.values()):
                flash("All required fields marked with an asterisk (*) must be filled.", "error")
                return render_template('destinations/form.html', destination=request.form, is_edit=False)

            if not is_valid_http_url(primary_official_source_url):
                flash("Primary official portal URL must be a valid web address starting with http:// or https://", "error")
                return render_template('destinations/form.html', destination=request.form, is_edit=False)

            if supporting_source_urls:
                for u in split_urls(supporting_source_urls):
                    if not is_valid_http_url(u):
                        flash("Supporting source URLs must be valid web addresses starting with http:// or https:// (separated by | if multiple).", "error")
                        return render_template('destinations/form.html', destination=request.form, is_edit=False)

            with get_db_cursor(commit=True) as cursor:
                cursor.execute("""
                    INSERT INTO destination_core (place_name, locality_city, district, state_ut, category)
                    VALUES (%s, %s, %s, %s, %s)
                """, (place_name, locality_city, district, state_ut, category))

                dest_id = cursor.lastrowid

                cursor.execute("""
                    INSERT INTO destination_details (
                        destination_id, description, best_time_to_visit, how_to_reach,
                        major_attractions, entry_fee_text, opening_hours_text,
                        primary_official_source_url, supporting_source_urls, local_languages
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    dest_id, description, best_time_to_visit, how_to_reach,
                    major_attractions, entry_fee_text, opening_hours_text,
                    primary_official_source_url, supporting_source_urls if supporting_source_urls else None,
                    local_languages
                ))

            flash(f"Destination '{place_name}' successfully created in database!", "success")
            return redirect(url_for('destination_detail', destination_id=dest_id))

        return render_template('destinations/form.html', destination=None, is_edit=False)

    except DatabaseConnectionError as e:
        return render_template('errors/db_unavailable.html', db_message=str(e)), 503
    except Exception as e:
        app.logger.error("Error creating destination: %s", e, exc_info=True)
        flash("An error occurred while creating the destination. Please check your inputs.", "error")
        return render_template('destinations/form.html', destination=request.form, is_edit=False)


@app.route('/destinations/<int:destination_id>/edit', methods=['GET', 'POST'])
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
            place_name = request.form.get('place_name', '').strip()
            locality_city = request.form.get('locality_city', '').strip()
            district = request.form.get('district', '').strip()
            state_ut = request.form.get('state_ut', '').strip()
            category = request.form.get('category', '').strip()

            description = request.form.get('description', '').strip()
            best_time_to_visit = request.form.get('best_time_to_visit', '').strip()
            how_to_reach = request.form.get('how_to_reach', '').strip()
            major_attractions = request.form.get('major_attractions', '').strip()
            entry_fee_text = request.form.get('entry_fee_text', '').strip()
            opening_hours_text = request.form.get('opening_hours_text', '').strip()
            primary_official_source_url = request.form.get('primary_official_source_url', '').strip()
            supporting_source_urls = request.form.get('supporting_source_urls', '').strip()
            local_languages = request.form.get('local_languages', '').strip()

            required_map = {
                'place_name': place_name,
                'locality_city': locality_city,
                'district': district,
                'state_ut': state_ut,
                'category': category,
                'description': description,
                'best_time_to_visit': best_time_to_visit,
                'how_to_reach': how_to_reach,
                'major_attractions': major_attractions,
                'entry_fee_text': entry_fee_text,
                'opening_hours_text': opening_hours_text,
                'primary_official_source_url': primary_official_source_url,
                'local_languages': local_languages
            }
            if any(not val for val in required_map.values()):
                flash("All required fields marked with an asterisk (*) must be filled.", "error")
                form_data = dict(request.form)
                form_data['destination_id'] = destination_id
                return render_template('destinations/form.html', destination=form_data, is_edit=True)

            if not is_valid_http_url(primary_official_source_url):
                flash("Primary official portal URL must be a valid web address starting with http:// or https://", "error")
                form_data = dict(request.form)
                form_data['destination_id'] = destination_id
                return render_template('destinations/form.html', destination=form_data, is_edit=True)

            if supporting_source_urls:
                for u in split_urls(supporting_source_urls):
                    if not is_valid_http_url(u):
                        flash("Supporting source URLs must be valid web addresses starting with http:// or https:// (separated by | if multiple).", "error")
                        form_data = dict(request.form)
                        form_data['destination_id'] = destination_id
                        return render_template('destinations/form.html', destination=form_data, is_edit=True)

            with get_db_cursor(commit=True) as cursor:
                cursor.execute("""
                    UPDATE destination_core
                    SET place_name = %s, locality_city = %s, district = %s, state_ut = %s, category = %s
                    WHERE destination_id = %s
                """, (place_name, locality_city, district, state_ut, category, destination_id))

                cursor.execute("SELECT destination_id FROM destination_details WHERE destination_id = %s", (destination_id,))
                if cursor.fetchone():
                    cursor.execute("""
                        UPDATE destination_details
                        SET description = %s, best_time_to_visit = %s, how_to_reach = %s,
                            major_attractions = %s, entry_fee_text = %s, opening_hours_text = %s,
                            primary_official_source_url = %s, supporting_source_urls = %s, local_languages = %s
                        WHERE destination_id = %s
                    """, (
                        description, best_time_to_visit, how_to_reach,
                        major_attractions, entry_fee_text, opening_hours_text,
                        primary_official_source_url, supporting_source_urls if supporting_source_urls else None,
                        local_languages, destination_id
                    ))
                else:
                    cursor.execute("""
                        INSERT INTO destination_details (
                            destination_id, description, best_time_to_visit, how_to_reach,
                            major_attractions, entry_fee_text, opening_hours_text,
                            primary_official_source_url, supporting_source_urls, local_languages
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        destination_id, description, best_time_to_visit, how_to_reach,
                        major_attractions, entry_fee_text, opening_hours_text,
                        primary_official_source_url, supporting_source_urls if supporting_source_urls else None,
                        local_languages
                    ))

            flash(f"Destination '{place_name}' successfully updated!", "success")
            return redirect(url_for('destination_detail', destination_id=destination_id))

        return render_template('destinations/form.html', destination=destination, is_edit=True)

    except DatabaseConnectionError as e:
        return render_template('errors/db_unavailable.html', db_message=str(e)), 503
    except Exception as e:
        app.logger.error("Error updating destination %s: %s", destination_id, e, exc_info=True)
        flash("An error occurred while updating the destination.", "error")
        form_data = dict(request.form)
        form_data['destination_id'] = destination_id
        return render_template('destinations/form.html', destination=form_data, is_edit=True)


@app.route('/destinations/<int:destination_id>/delete', methods=['POST'])
@admin_required
def destination_delete(destination_id):
    try:
        trip_references = fetch_all("""
            SELECT DISTINCT t.trip_name
            FROM trip_plan_destinations s
            JOIN trip_plans t ON s.trip_id = t.trip_id
            WHERE s.destination_id = %s
        """, (destination_id,))

        if trip_references:
            trips_str = ", ".join([f"'{r['trip_name']}'" for r in trip_references[:3]])
            flash(
                f"Cannot delete destination: It is currently part of active trip plan(s) ({trips_str}). "
                f"Please remove it from those itineraries before deleting it.",
                "error"
            )
            return redirect(url_for('manage_destinations'))

        dest = fetch_one("SELECT place_name FROM destination_core WHERE destination_id = %s", (destination_id,))
        if dest:
            execute_query("DELETE FROM destination_core WHERE destination_id = %s", (destination_id,))
            flash(f"Destination '{dest['place_name']}' was successfully deleted from the database.", "success")

        return redirect(url_for('manage_destinations'))

    except Exception as e:
        app.logger.error("Error deleting destination %s: %s", destination_id, e, exc_info=True)
        flash("An unexpected error occurred while deleting the destination.", "error")
        return redirect(url_for('manage_destinations'))


# ----------------------------------------------------------------------------
# Application Entry Point
# ----------------------------------------------------------------------------
if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=Config.DEBUG)
