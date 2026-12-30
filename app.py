"""
app.py - YatraSetu V3 Flask Application Entry Point
Multi-User Indian Destination Explorer & Personalized Trip Planner.
Modular architecture across `blueprints/` and `services/` while preserving
all canonical Flask endpoint names and patchable database hooks.
"""

import gzip
import hmac
import json
import os
from flask import Flask, abort, jsonify, render_template, request, send_from_directory, session
from werkzeug.middleware.proxy_fix import ProxyFix
from config import Config
from db import (
    DatabaseConnectionError,
    DatabaseQueryError,
    check_db_connection,  # noqa: F401 - re-exported for db_proxy & tests
    execute_query,  # noqa: F401 - re-exported for db_proxy & tests
    fetch_all,  # noqa: F401 - re-exported for db_proxy & tests
    fetch_one,
    get_db_cursor,  # noqa: F401 - re-exported for db_proxy & tests
)
from services.auth_helpers import ensure_csrf_token, get_current_user, is_admin_configured, is_admin_session_valid
from services.catalog_service import ALLOWED_STATES, ALLOWED_TEMPLE_CATEGORIES
from services.oauth_service import init_oauth
from services.rate_limit import _MEM_BUCKETS as _LOGIN_ATTEMPTS  # noqa: F401 - re-exported for tests
from services.security import (
    apply_security_headers,
    is_safe_redirect_url,  # noqa: F401 - re-exported for tests
    is_valid_http_url,  # noqa: F401 - re-exported for tests
)
from blueprints.public import budget_compare, destination_detail, destination_list, discover, home, public_bp
from blueprints.auth import auth_bp
from blueprints.account import account_bp
from blueprints.trips import (
    trip_add_stop,
    trip_add_stop_from_dest,
    trip_create,
    trip_delete,
    trip_delete_stop,
    trip_detail,
    trip_edit,
    trip_list,
    trip_move_stop,
    trip_update_stop,
)
from blueprints.admin import (
    admin_login,
    admin_logout,
    assign_legacy_trip,
    budget_create,
    budget_delete,
    budget_edit,
    delete_legacy_trip,
    destination_create,
    destination_delete,
    destination_edit,
    destination_restore,
    manage_budgets,
    manage_destinations,
    manage_legacy_trips,
)


ALLOWED_CATEGORIES = [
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
    'Heritage',
    'Religious/Pilgrimage',
]


def generate_csrf_token():
    """Generates or retrieves the session-bound CSRF token."""
    return ensure_csrf_token()


# ----------------------------------------------------------------------------
# Template Filters & Image Metadata Helpers
# ----------------------------------------------------------------------------
def split_urls(url_string):
    if not url_string:
        return []
    return [u.strip() for u in str(url_string).replace(';', '|').split('|') if u.strip()]


def format_location(dest_or_locality, district=None, state=None, append_district=False):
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
    if state and state.lower() not in current_text.lower():
        parts.append(state)
    return ", ".join(parts)


_IMAGE_METADATA_CACHE = None
_IMAGE_VARIANTS_CACHE = None


def reset_image_metadata_cache():
    global _IMAGE_METADATA_CACHE, _IMAGE_VARIANTS_CACHE
    _IMAGE_METADATA_CACHE = None
    _IMAGE_VARIANTS_CACHE = None


def format_inr(value):
    """Format a numeric rupee amount with Indian digit grouping and no decimals (e.g. ₹4,500, ₹1,25,000)."""
    from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
    if value is None or value == '':
        return '—'
    try:
        rounded = int(Decimal(str(value)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError, TypeError):
        return str(value)
    sign = '-' if rounded < 0 else ''
    digits = str(abs(rounded))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        formatted = ','.join(groups) + ',' + tail
    else:
        formatted = digits
    return f"{sign}\u20b9{formatted}"


def get_destination_image(destination_id):
    global _IMAGE_METADATA_CACHE, _IMAGE_VARIANTS_CACHE
    dest_dir = os.path.join(app.root_path, 'static', 'images', 'destinations')
    if _IMAGE_METADATA_CACHE is None:
        _IMAGE_METADATA_CACHE = {}
        json_path = os.path.join(dest_dir, 'image_metadata.json')
        if os.path.exists(json_path):
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    for item in json.load(f):
                        _IMAGE_METADATA_CACHE[item['destination_id']] = item
            except Exception as e:
                app.logger.warning("Could not read image_metadata.json: %s", type(e).__name__)
    if _IMAGE_VARIANTS_CACHE is None:
        _IMAGE_VARIANTS_CACHE = {}
        variants_path = os.path.join(dest_dir, 'variants.json')
        if os.path.exists(variants_path):
            try:
                with open(variants_path, 'r', encoding='utf-8') as f:
                    _IMAGE_VARIANTS_CACHE = json.load(f)
            except Exception as e:
                app.logger.warning("Could not read variants.json: %s", type(e).__name__)
    try:
        d_id = int(destination_id)
    except (ValueError, TypeError):
        return None
    meta = _IMAGE_METADATA_CACHE.get(d_id)
    if meta and meta.get('filename'):
        rel_path = f"images/destinations/{meta['filename']}"
        full_path = os.path.join(dest_dir, meta['filename'])
        if os.path.exists(full_path):
            res = dict(meta)
            res['path'] = rel_path
            variant = _IMAGE_VARIANTS_CACHE.get(str(d_id))
            if variant:
                if variant.get('width'):
                    res['width'] = variant['width']
                if variant.get('height'):
                    res['height'] = variant['height']
                srcset_entries = []
                for key in ('w400', 'w800'):
                    v = variant.get(key)
                    if v and v.get('filename') and v.get('width'):
                        v_full = os.path.join(dest_dir, v['filename'])
                        if os.path.exists(v_full):
                            v_rel = f"images/destinations/{v['filename']}"
                            res[f'{key}_path'] = v_rel
                            res[f'{key}_width'] = v['width']
                            srcset_entries.append((v_rel, v['width']))
                if srcset_entries:
                    res['srcset_items'] = srcset_entries
            return res
    return None


def category_badge(category):
    if not category:
        return 'badge-default'
    cat_lower = str(category).lower()
    if 'shakta' in cat_lower or 'devi' in cat_lower or 'religio' in cat_lower or 'pilgrim' in cat_lower:
        return 'badge-religious'
    if 'shaiva' in cat_lower or 'sun' in cat_lower or 'heritage' in cat_lower or 'complex' in cat_lower:
        return 'badge-heritage'
    if 'vaishnava' in cat_lower or 'brahma' in cat_lower:
        return 'badge-cultural'
    if 'rock-cut' in cat_lower or 'cave' in cat_lower:
        return 'badge-nature'
    if 'jain' in cat_lower or 'buddhist' in cat_lower:
        return 'badge-beach'
    if 'wildlife' in cat_lower:
        return 'badge-wildlife'
    if 'beach' in cat_lower or 'coastal' in cat_lower:
        return 'badge-beach'
    if 'nature' in cat_lower:
        return 'badge-nature'
    if 'cultur' in cat_lower:
        return 'badge-cultural'
    return 'badge-default'


def pagination_window(current_page, total_pages, radius=1):
    """Returns compact page numbers with None for ellipses (e.g. [1, None, 4, 5, 6, None, 34])."""
    try:
        cur = int(current_page)
        tot = int(total_pages)
    except (ValueError, TypeError):
        return []
    if tot <= 1:
        return []
    pages = {1, tot}
    for p in range(max(1, cur - radius), min(tot, cur + radius) + 1):
        pages.add(p)
    out = []
    prev = None
    for p in sorted(pages):
        if prev is not None and p - prev > 1:
            out.append(None)
        out.append(p)
        prev = p
    return out


def create_app():
    Config.validate_production_config()
    flask_app = Flask(__name__)
    flask_app.config.from_object(Config)

    # Trust reverse-proxy forwarded headers only when explicitly configured (F1)
    proxy_hops = int(flask_app.config.get('TRUSTED_PROXY_COUNT', 0) or 0)
    if proxy_hops > 0:
        flask_app.wsgi_app = ProxyFix(
            flask_app.wsgi_app,
            x_for=proxy_hops,
            x_proto=proxy_hops,
            x_host=proxy_hops,
        )

    # Register Jinja globals & filters
    flask_app.jinja_env.globals['csrf_token'] = generate_csrf_token
    flask_app.jinja_env.globals['get_destination_image'] = get_destination_image
    flask_app.jinja_env.globals['category_badge'] = category_badge
    flask_app.jinja_env.globals['pagination_window'] = pagination_window
    flask_app.jinja_env.filters['split_urls'] = split_urls
    flask_app.jinja_env.filters['format_location'] = format_location
    flask_app.jinja_env.filters['format_inr'] = format_inr
    flask_app.jinja_env.filters['destination_image'] = get_destination_image
    flask_app.jinja_env.filters['category_badge'] = category_badge

    # Initialize official Authlib OAuth clients (Google & GitHub)
    init_oauth(flask_app)

    if not Config.SECRET_KEY_FROM_ENV and not flask_app.config.get('TESTING'):
        flask_app.logger.warning(
            "SECRET_KEY is not set in the environment; using an ephemeral per-process key. "
            "Set a strong persistent SECRET_KEY in .env before production deployment."
        )

    # CSRF Protection
    @flask_app.before_request
    def csrf_protect():
        if flask_app.config.get('WTF_CSRF_ENABLED') is False or flask_app.config.get('TESTING_CSRF_DISABLE'):
            return
        if request.method in ('POST', 'PUT', 'DELETE', 'PATCH'):
            if request.endpoint and 'static' in request.endpoint:
                return
            token = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token')
            session_token = session.get('_csrf_token')
            if not token or not session_token or not hmac.compare_digest(
                str(token).encode('utf-8'),
                str(session_token).encode('utf-8'),
            ):
                flask_app.logger.warning("CSRF validation failed for %s %s", request.method, request.path)
                abort(400, description="Your form session expired or could not be verified. Please refresh the page and try again.")

    _static_ver_cache = {}
    _compressible_mimetypes = {
        'text/html',
        'text/css',
        'text/plain',
        'application/javascript',
        'text/javascript',
        'application/json',
        'application/xml',
        'image/svg+xml',
    }

    @flask_app.url_defaults
    def add_static_version(endpoint, values):
        if endpoint != 'static' or 'filename' not in values or 'v' in values:
            return
        rel = str(values['filename']).replace('\\', '/')
        static_root = os.path.abspath(flask_app.static_folder)
        target = os.path.abspath(os.path.join(static_root, rel))
        try:
            if os.path.commonpath([static_root, target]) != static_root or not os.path.isfile(target):
                return
            st = os.stat(target)
            cached = _static_ver_cache.get(rel)
            if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
                values['v'] = cached[2]
                return
            ver = f"{int(st.st_mtime):x}{st.st_size:x}"
            _static_ver_cache[rel] = (st.st_mtime_ns, st.st_size, ver)
            values['v'] = ver
        except OSError:
            return

    def _maybe_gzip(response):
        if response.status_code != 200 or 'Content-Encoding' in response.headers:
            return response
        if 'gzip' not in (request.headers.get('Accept-Encoding') or '').lower():
            return response
        if response.mimetype not in _compressible_mimetypes:
            return response
        old_iter = response.response if response.direct_passthrough else None
        if response.direct_passthrough:
            response.direct_passthrough = False
        try:
            raw = response.get_data()
        finally:
            close_fn = getattr(old_iter, 'close', None)
            if callable(close_fn):
                close_fn()
        if len(raw) < 512:
            return response
        compressed = gzip.compress(raw, compresslevel=5)
        if len(compressed) >= len(raw):
            return response
        response.set_data(compressed)
        response.headers['Content-Encoding'] = 'gzip'
        response.headers['Content-Length'] = str(len(compressed))
        vary = response.headers.get('Vary')
        if not vary:
            response.headers['Vary'] = 'Accept-Encoding'
        elif 'accept-encoding' not in vary.lower():
            response.headers['Vary'] = f"{vary}, Accept-Encoding"
        return response

    # Defense-in-depth HTTP security headers + no-store for authenticated/personalized/auth routes
    @flask_app.after_request
    def add_security_headers(response):
        p = request.path or ''
        if p.startswith('/static/'):
            if response.status_code == 200 and request.args.get('v'):
                response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
            response = _maybe_gzip(response)
            return apply_security_headers(
                response,
                is_sensitive=False,
                https_enabled=bool(flask_app.config.get('SESSION_COOKIE_SECURE')),
            )
        has_session = bool(session.get('user_id') or session.get('is_admin'))
        sensitive = (
            has_session
            or p.startswith('/account')
            or p.startswith('/admin')
            or p.startswith('/manage')
            or p.startswith('/auth/')
            or p in ('/login', '/register', '/forgot-password')
            or p.startswith('/reset-password')
            or p.startswith('/verify-email')
        )
        response = _maybe_gzip(response)
        return apply_security_headers(
            response,
            is_sensitive=sensitive,
            https_enabled=bool(flask_app.config.get('SESSION_COOKIE_SECURE')),
        )

    # Template context (safe non-secret metadata only; dynamic catalog counts for SEO/labels)
    @flask_app.context_processor
    def inject_context():
        user = get_current_user()
        base_url = (flask_app.config.get('APP_BASE_URL') or request.url_root).rstrip('/')
        canonical = f"{base_url}{request.path}"
        catalog_total = None
        if not hasattr(flask_app, '_ys_catalog_count_cache'):
            flask_app._ys_catalog_count_cache = {'val': None, 'ts': 0.0}
        import time as _t
        now = _t.time()
        cache = flask_app._ys_catalog_count_cache
        if cache['val'] is not None and (now - cache['ts']) < 60 and not flask_app.config.get('TESTING'):
            catalog_total = cache['val']
        elif not flask_app.config.get('TESTING'):
            try:
                row = fetch_one("SELECT COUNT(*) AS c FROM destination_core WHERE is_active = 1")
                if row and 'c' in row:
                    catalog_total = int(row['c'])
                    cache['val'] = catalog_total
                    cache['ts'] = now
            except Exception:
                catalog_total = None
        admin_active = is_admin_session_valid()
        return {
            'current_user': user,
            'is_authenticated': bool(user),
            'is_admin': admin_active,
            'admin_username': session.get('admin_username', '') if admin_active else '',
            'admin_role': session.get('admin_role', '') if admin_active else '',
            'admin_configured': is_admin_configured(),
            'login_required_for_catalog': bool(flask_app.config.get('LOGIN_REQUIRED_FOR_CATALOG', True)),
            'allowed_categories': ALLOWED_TEMPLE_CATEGORIES,
            'allowed_states': ALLOWED_STATES,
            'canonical_url': canonical,
            'app_base_url': base_url,
            'og_image_url': f"{base_url}/static/images/og-preview.png",
            'catalog_total_count': catalog_total,
        }

    # Error handlers (strictly generic user-facing copy; diagnostics stay in server logs)
    @flask_app.errorhandler(DatabaseConnectionError)
    def handle_db_connection_error(error):
        flask_app.logger.error("Service unavailable (DB/throttling) on %s %s: %s", request.method, request.path, type(error).__name__)
        return render_template('errors/db_unavailable.html'), 503

    @flask_app.errorhandler(DatabaseQueryError)
    def handle_db_query_error(error):
        flask_app.logger.error("Database query error on %s %s: %s", request.method, request.path, type(error).__name__)
        return render_template('errors/500.html'), 500

    @flask_app.errorhandler(400)
    def handle_bad_request(error):
        desc = getattr(error, 'description', 'The request could not be processed. Please refresh the page and try again.')
        return render_template('errors/400.html', error_message=str(desc)), 400

    @flask_app.errorhandler(401)
    def handle_unauthorized(error):
        p = (request.path or '').lower()
        is_admin_route = (
            p.startswith('/admin')
            or p.startswith('/manage')
            or p.startswith('/destinations/new')
            or p.endswith(('/edit', '/delete', '/restore')) and p.startswith('/destinations/')
        )
        return render_template('errors/401.html', is_admin_route=is_admin_route), 401

    @flask_app.errorhandler(403)
    def handle_forbidden(error):
        return render_template('errors/403.html'), 403

    @flask_app.errorhandler(404)
    def handle_not_found(error):
        return render_template('errors/404.html'), 404

    @flask_app.errorhandler(413)
    def handle_payload_too_large(error):
        return render_template('errors/400.html', error_message="The submitted request exceeded the maximum allowed size."), 413

    @flask_app.errorhandler(500)
    def handle_internal_error(error):
        flask_app.logger.error("Unhandled internal error on %s %s", request.method, request.path)
        return render_template('errors/500.html'), 500

    # Register blueprints for new V3 namespaces
    flask_app.register_blueprint(public_bp)
    flask_app.register_blueprint(auth_bp)
    flask_app.register_blueprint(account_bp)

    # Register existing canonical endpoints with original names to preserve all url_for() contracts
    flask_app.add_url_rule('/', endpoint='home', view_func=home)
    flask_app.add_url_rule('/discover', endpoint='discover', view_func=discover)
    flask_app.add_url_rule('/destinations', endpoint='destination_list', view_func=destination_list)
    flask_app.add_url_rule('/destinations/<int:destination_id>', endpoint='destination_detail', view_func=destination_detail)
    flask_app.add_url_rule('/budgets', endpoint='budget_compare', view_func=budget_compare)

    flask_app.add_url_rule('/trips', endpoint='trip_list', view_func=trip_list)
    flask_app.add_url_rule('/trips/create', endpoint='trip_create', view_func=trip_create, methods=['POST'])
    flask_app.add_url_rule('/trips/<int:trip_id>', endpoint='trip_detail', view_func=trip_detail)
    flask_app.add_url_rule('/trips/<int:trip_id>/edit', endpoint='trip_edit', view_func=trip_edit, methods=['GET', 'POST'])
    flask_app.add_url_rule('/trips/<int:trip_id>/delete', endpoint='trip_delete', view_func=trip_delete, methods=['POST'])
    flask_app.add_url_rule('/trips/<int:trip_id>/stops/add', endpoint='trip_add_stop', view_func=trip_add_stop, methods=['POST'])
    flask_app.add_url_rule('/trips/<int:trip_id>/stops/<int:stop_id>/update', endpoint='trip_update_stop', view_func=trip_update_stop, methods=['POST'])
    flask_app.add_url_rule('/destinations/<int:destination_id>/add-to-trip', endpoint='trip_add_stop_from_dest', view_func=trip_add_stop_from_dest, methods=['POST'])
    flask_app.add_url_rule('/trips/<int:trip_id>/stops/<int:stop_id>/delete', endpoint='trip_delete_stop', view_func=trip_delete_stop, methods=['POST'])
    flask_app.add_url_rule('/trips/<int:trip_id>/stops/<int:stop_id>/move/<direction>', endpoint='trip_move_stop', view_func=trip_move_stop, methods=['POST'])

    flask_app.add_url_rule('/admin/login', endpoint='admin_login', view_func=admin_login, methods=['GET', 'POST'])
    flask_app.add_url_rule('/admin/logout', endpoint='admin_logout', view_func=admin_logout, methods=['POST'])
    flask_app.add_url_rule('/manage/destinations', endpoint='manage_destinations', view_func=manage_destinations)
    flask_app.add_url_rule('/destinations/new', endpoint='destination_create', view_func=destination_create, methods=['GET', 'POST'])
    flask_app.add_url_rule('/destinations/<int:destination_id>/edit', endpoint='destination_edit', view_func=destination_edit, methods=['GET', 'POST'])
    flask_app.add_url_rule('/destinations/<int:destination_id>/delete', endpoint='destination_delete', view_func=destination_delete, methods=['POST'])
    flask_app.add_url_rule('/destinations/<int:destination_id>/restore', endpoint='destination_restore', view_func=destination_restore, methods=['POST'])
    flask_app.add_url_rule('/manage/legacy-trips', endpoint='manage_legacy_trips', view_func=manage_legacy_trips)
    flask_app.add_url_rule('/manage/legacy-trips/<int:trip_id>/assign', endpoint='assign_legacy_trip', view_func=assign_legacy_trip, methods=['POST'])
    flask_app.add_url_rule('/manage/legacy-trips/<int:trip_id>/delete', endpoint='delete_legacy_trip', view_func=delete_legacy_trip, methods=['POST'])
    flask_app.add_url_rule('/manage/budgets', endpoint='manage_budgets', view_func=manage_budgets)
    flask_app.add_url_rule('/manage/budgets/new', endpoint='budget_create', view_func=budget_create, methods=['GET', 'POST'])
    flask_app.add_url_rule('/manage/budgets/<int:budget_id>/edit', endpoint='budget_edit', view_func=budget_edit, methods=['GET', 'POST'])
    flask_app.add_url_rule('/manage/budgets/<int:budget_id>/delete', endpoint='budget_delete', view_func=budget_delete, methods=['POST'])

    @flask_app.route('/healthz')
    def healthz():
        try:
            row = fetch_one("SELECT 1 AS ok")
            if row and row.get('ok') == 1:
                return jsonify({'status': 'ok'}), 200
        except Exception:
            pass
        return jsonify({'status': 'unavailable'}), 503

    @flask_app.route('/favicon.ico')
    def favicon():
        return send_from_directory(
            os.path.join(flask_app.static_folder, 'images'),
            'favicon.ico',
            mimetype='image/x-icon',
        )

    return flask_app


app = create_app()


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=Config.DEBUG)
