"""
blueprints/public.py - Public Discovery, Destinations, Collections, Budgets, Legal & SEO
Registers core public endpoints without prefix so existing url_for() contracts remain intact.
"""

import math
from datetime import datetime, timezone
from flask import Blueprint, Response, abort, current_app, redirect, render_template, request, url_for
from db import DatabaseConnectionError, escape_like
from services.auth_helpers import catalog_login_required, get_current_user
from services.catalog_service import CURATED_COLLECTIONS, FAQS, REGION_MAP, get_collection_by_slug
from services.db_proxy import fetch_all, fetch_one


public_bp = Blueprint('public', __name__)


def _get_saved_destination_ids(user):
    if not user:
        return set()
    try:
        rows = fetch_all("""
            SELECT sd.destination_id
            FROM saved_destinations sd
            INNER JOIN destination_core c ON sd.destination_id = c.destination_id
            WHERE sd.user_id = %s AND c.is_active = 1
        """, (user['user_id'],))
        return {int(r['destination_id']) for r in rows if isinstance(r, dict) and 'destination_id' in r}
    except Exception:
        return set()


def _compute_region_counts(phase_state_counts):
    """Compute phase-aware counts so states appearing across multiple phases never double-count."""
    by_phase = {}
    by_phase_states = {}
    for r in phase_state_counts:
        if not isinstance(r, dict) or 'c' not in r:
            continue
        cnt = int(r['c'])
        ph = r.get('phase')
        st = r.get('state_ut')
        if ph:
            by_phase[ph] = by_phase.get(ph, 0) + cnt
            if st and cnt > 0:
                by_phase_states.setdefault(ph, set()).add(st)
    regions = []
    for name, meta in REGION_MAP.items():
        phase_key = meta['phase']
        if by_phase:
            total = by_phase.get(phase_key, 0)
            st_cnt = len(by_phase_states.get(phase_key, set()))
        else:
            # Backward-compatible fallback for older fixtures supplying state_ut only
            total = sum(int(r['c']) for r in phase_state_counts if isinstance(r, dict) and 'c' in r and r.get('state_ut') in meta['states'])
            st_cnt = len({r.get('state_ut') for r in phase_state_counts if isinstance(r, dict) and 'c' in r and r.get('state_ut') in meta['states'] and int(r.get('c', 0)) > 0})
        regions.append({
            'name': meta.get('display_name', name),
            'slug': meta['slug'],
            'summary': meta['summary'],
            'state_count': st_cnt,
            'dest_count': total,
        })
    return regions


def _safe_db_msg(err):
    current_app.logger.error("Public DB unavailable: %s", type(err).__name__)
    return ""


def home():
    """
    Public landing page for guests; redirects signed-in travellers to their dashboard.
    Queries strictly minimal public fields (destination_id, place_name, state_ut) —
    never sends descriptions, budgets, or visiting logistics to guests.
    """
    user = get_current_user(raise_on_db_error=True)
    if user:
        return redirect(url_for('account.dashboard'))

    try:
        rows = fetch_all("""
            SELECT serial_no, destination_id, place_name, state_ut
            FROM destination_core
            WHERE is_active = 1
            ORDER BY serial_no ASC, destination_id ASC
        """)
        get_img = current_app.jinja_env.globals.get('get_destination_image')
        by_id = {int(r['destination_id']): r for r in rows if isinstance(r, dict) and 'destination_id' in r}

        preferred_orbit = [20, 15, 81, 108, 119, 129, 141, 72, 90, 103]
        orbit_picks = []
        for oid in preferred_orbit:
            row = by_id.get(oid)
            if row and get_img and get_img(oid):
                orbit_picks.append({
                    'destination_id': int(row['destination_id']),
                    'place_name': row['place_name'],
                    'state_ut': row['state_ut'],
                })
            if len(orbit_picks) >= 8:
                break
        if len(orbit_picks) < 8:
            seen_o = {x['destination_id'] for x in orbit_picks}
            for row in rows:
                did = int(row['destination_id']) if isinstance(row, dict) and 'destination_id' in row else None
                if did and did not in seen_o and get_img and get_img(did):
                    orbit_picks.append({
                        'destination_id': did,
                        'place_name': row['place_name'],
                        'state_ut': row['state_ut'],
                    })
                    seen_o.add(did)
                if len(orbit_picks) >= 8:
                    break

        preferred_preview = [90, 107, 127, 134, 140, 121, 94, 103]
        preview_destinations = []
        for pid in preferred_preview:
            row = by_id.get(pid)
            if row and get_img and get_img(pid):
                preview_destinations.append({
                    'destination_id': int(row['destination_id']),
                    'place_name': row['place_name'],
                    'state_ut': row['state_ut'],
                })
            if len(preview_destinations) >= 6:
                break
        if len(preview_destinations) < 6:
            seen_p = {x['destination_id'] for x in preview_destinations}
            for row in rows:
                did = int(row['destination_id']) if isinstance(row, dict) and 'destination_id' in row else None
                if did and did not in seen_p and get_img and get_img(did):
                    preview_destinations.append({
                        'destination_id': did,
                        'place_name': row['place_name'],
                        'state_ut': row['state_ut'],
                    })
                    seen_p.add(did)
                if len(preview_destinations) >= 6:
                    break

        landing_faqs = [
            {
                'q': 'Why do I need an account to explore YatraSetu?',
                'a': 'Signing in unlocks the full destination catalogue, saved shortlists, indicative 3-city budget breakdowns, and private itineraries linked exclusively to your account.',
            },
            {
                'q': 'Is creating a YatraSetu account free?',
                'a': 'Yes. There are no subscription fees, payment forms, or paid tiers.',
            },
            {
                'q': 'Are my saved places and itineraries private?',
                'a': 'Yes. Every itinerary, stop note, and bookmarked destination is accessible only to your signed-in account.',
            },
            {
                'q': 'Can I delete my account later?',
                'a': 'Yes. You can permanently remove your account and personal trip plans from Profile Settings at any time.',
            },
        ]

        return render_template(
            'landing.html',
            orbit_picks=orbit_picks,
            preview_destinations=preview_destinations,
            landing_faqs=landing_faqs,
            feature_ids={'discover': 81, 'budgets': 20, 'trips': 108},
        )
    except DatabaseConnectionError as e:
        _safe_db_msg(e)
        return render_template('errors/db_unavailable.html'), 503


@catalog_login_required
def discover():
    try:
        stats_row = fetch_one("""
            SELECT
                COUNT(*) AS total_destinations,
                COUNT(DISTINCT state_ut) AS total_states,
                COUNT(DISTINCT category) AS total_categories,
                (
                    SELECT COUNT(*)
                    FROM budget_estimates b
                    INNER JOIN destination_core c2 ON b.destination_id = c2.destination_id
                    WHERE c2.is_active = 1
                ) AS total_budgets
            FROM destination_core
            WHERE is_active = 1
        """) or {}
        stats = {
            'total_destinations': stats_row.get('total_destinations', 0),
            'total_states': stats_row.get('total_states', 0),
            'total_categories': stats_row.get('total_categories', 0),
            'total_budgets': stats_row.get('total_budgets', 0),
        }

        highlights = fetch_all("""
            SELECT c.serial_no, c.destination_id, c.place_name, c.locality_city, c.state_ut, c.category,
                   d.description,
                   EXISTS (SELECT 1 FROM budget_estimates b WHERE b.destination_id = c.destination_id) AS has_budget
            FROM destination_core c
            LEFT JOIN destination_details d ON c.destination_id = d.destination_id
            WHERE c.is_active = 1
            ORDER BY c.serial_no ASC, c.destination_id ASC
            LIMIT 6
        """)

        discoveries = fetch_all("""
            SELECT c.serial_no, c.destination_id, c.place_name, c.locality_city, c.state_ut, c.category,
                   d.best_time_to_visit, d.description
            FROM destination_core c
            LEFT JOIN destination_details d ON c.destination_id = d.destination_id
            WHERE c.is_active = 1
            ORDER BY c.serial_no DESC, c.destination_id DESC
            LIMIT 3
        """)

        state_counts = fetch_all("""
            SELECT phase, state_ut, COUNT(*) AS c
            FROM destination_core
            WHERE is_active = 1
            GROUP BY phase, state_ut
            ORDER BY phase ASC, state_ut ASC
        """)
        regions = [r for r in _compute_region_counts(state_counts) if r['dest_count'] > 0]

        # Build collection previews and orbit showcase from a single active-catalogue query
        preview_rows = fetch_all("""
            SELECT serial_no, destination_id, place_name, locality_city, state_ut, category
            FROM destination_core
            WHERE is_active = 1
            ORDER BY serial_no ASC, destination_id ASC
        """)
        by_id = {int(r['destination_id']): r for r in preview_rows if isinstance(r, dict) and 'destination_id' in r}
        all_collections = []
        for col in CURATED_COLLECTIONS:
            matched = [by_id[did] for did in col['destination_ids'] if did in by_id]
            lead_id = matched[0]['destination_id'] if matched else (col['destination_ids'][0] if col['destination_ids'] else None)
            all_collections.append({
                **col,
                'count': len(matched) if matched else len(col['destination_ids']),
                'lead_destination_id': lead_id,
                'sample_names': [m['place_name'] for m in matched[:3]],
            })
        total_collections = len(all_collections)
        collections = all_collections[:6]

        # Orbit showcase picks reuse preview_rows (avoids a duplicate full-table scan)
        orbit_picks = []
        get_img = current_app.jinja_env.globals.get('get_destination_image')
        preferred_ids = [20, 15, 81, 108, 119, 129, 141, 72, 90, 103]
        for oid in preferred_ids:
            row = by_id.get(oid)
            if row and get_img and get_img(oid):
                orbit_picks.append(row)
            if len(orbit_picks) >= 8:
                break
        if len(orbit_picks) < 8:
            seen_o = {int(x['destination_id']) for x in orbit_picks}
            for row in preview_rows:
                did = int(row['destination_id']) if isinstance(row, dict) and 'destination_id' in row else None
                if did and did not in seen_o and get_img and get_img(did):
                    orbit_picks.append(row)
                    seen_o.add(did)
                if len(orbit_picks) >= 8:
                    break

        user = get_current_user()
        saved_ids = _get_saved_destination_ids(user)

        return render_template(
            'index.html',
            stats=stats,
            highlights=highlights,
            discoveries=discoveries,
            regions=regions,
            collections=collections,
            total_collections=total_collections,
            orbit_picks=orbit_picks,
            faqs=FAQS,
            saved_ids=saved_ids,
        )
    except DatabaseConnectionError as e:
        _safe_db_msg(e)
        return render_template('errors/db_unavailable.html'), 503


@catalog_login_required
def destination_list():
    try:
        search_query = request.args.get('q', '').strip()[:120]
        selected_state = request.args.get('state', '').strip()[:100]
        selected_category = request.args.get('category', '').strip()[:100]
        selected_region = request.args.get('region', '').strip().lower()[:40]
        selected_sort = request.args.get('sort', 'serial').strip().lower()[:20]
        sort_clauses = {
            'serial': 'c.serial_no ASC, c.destination_id ASC',
            'name_asc': 'c.place_name ASC, c.destination_id ASC',
            'name_desc': 'c.place_name DESC, c.destination_id ASC',
            'state': 'c.state_ut ASC, c.place_name ASC, c.destination_id ASC',
        }
        if selected_sort not in sort_clauses:
            selected_sort = 'serial'
        order_sql = sort_clauses[selected_sort]

        selected_region_phase = ''
        selected_region_name = ''
        if selected_region:
            for r_name, meta in REGION_MAP.items():
                if meta['slug'] == selected_region:
                    selected_region_phase = meta['phase']
                    selected_region_name = meta.get('display_name', r_name)
                    break
            if not selected_region_phase:
                selected_region = ''

        try:
            page = int(request.args.get('page', 1))
            if page < 1:
                page = 1
        except (ValueError, TypeError):
            page = 1
        per_page = 9

        states = [row['state_ut'] for row in fetch_all(
            "SELECT DISTINCT state_ut FROM destination_core WHERE is_active = 1 ORDER BY state_ut ASC"
        ) if isinstance(row, dict) and 'state_ut' in row]
        categories = [row['category'] for row in fetch_all(
            "SELECT DISTINCT category FROM destination_core WHERE is_active = 1 ORDER BY category ASC"
        ) if isinstance(row, dict) and 'category' in row]

        where_clauses = ["c.is_active = 1"]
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

        if selected_region_phase:
            where_clauses.append("c.phase = %s")
            params.append(selected_region_phase)

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        count_query = f"SELECT COUNT(*) AS total FROM destination_core c {where_sql}"
        total_matches = fetch_one(count_query, params)['total']
        total_pages = max(1, math.ceil(total_matches / per_page))

        if page > total_pages:
            page = total_pages
        offset = (page - 1) * per_page

        dest_query = f"""
            SELECT c.serial_no, c.destination_id, c.place_name, c.locality_city, c.district, c.state_ut, c.category,
                   d.description,
                   EXISTS (SELECT 1 FROM budget_estimates b WHERE b.destination_id = c.destination_id) AS has_budget
            FROM destination_core c
            LEFT JOIN destination_details d ON c.destination_id = d.destination_id
            {where_sql}
            ORDER BY {order_sql}
            LIMIT %s OFFSET %s
        """
        destinations = fetch_all(dest_query, params + [per_page, offset])

        names_rows = fetch_all("SELECT DISTINCT place_name FROM destination_core WHERE is_active = 1 ORDER BY place_name ASC")
        place_names = [row['place_name'] for row in names_rows if isinstance(row, dict) and 'place_name' in row]

        user = get_current_user()
        saved_ids = _get_saved_destination_ids(user)

        return render_template(
            'destinations/list.html',
            destinations=destinations,
            states=states,
            categories=categories,
            region_options=[{'slug': m['slug'], 'name': m.get('display_name', n)} for n, m in REGION_MAP.items() if any(st in states for st in m['states'])],
            search_query=search_query,
            selected_state=selected_state,
            selected_category=selected_category,
            selected_region=selected_region,
            selected_region_name=selected_region_name,
            selected_sort=selected_sort,
            current_page=page,
            total_pages=total_pages,
            total_matches=total_matches,
            place_names=place_names,
            saved_ids=saved_ids,
        )
    except DatabaseConnectionError as e:
        _safe_db_msg(e)
        return render_template('errors/db_unavailable.html'), 503


@catalog_login_required
def destination_detail(destination_id):
    try:
        destination = fetch_one("""
            SELECT c.serial_no, c.destination_id, c.place_name, c.locality_city, c.district, c.state_ut, c.category,
                   c.phase, c.region_group, c.temple_tradition,
                   d.description, d.best_time_to_visit, d.how_to_reach, d.major_attractions,
                   d.entry_fee_text, d.opening_hours_text, d.primary_official_source_url,
                   d.supporting_source_urls, d.local_languages,
                   EXISTS (SELECT 1 FROM budget_estimates b WHERE b.destination_id = c.destination_id) AS has_budget
            FROM destination_core c
            LEFT JOIN destination_details d ON c.destination_id = d.destination_id
            WHERE c.destination_id = %s AND c.is_active = 1
        """, (destination_id,))

        if not destination:
            abort(404)

        user = get_current_user()
        trips = []
        is_saved = False
        if user:
            trips = fetch_all(
                "SELECT trip_id, trip_name, starting_city FROM trip_plans WHERE user_id = %s ORDER BY trip_name ASC",
                (user['user_id'],)
            )
            saved_row = fetch_one(
                "SELECT saved_id FROM saved_destinations WHERE user_id = %s AND destination_id = %s",
                (user['user_id'], destination_id)
            )
            is_saved = bool(saved_row)

        # Related temples prefer same state first, then same category (excluding self, limit 3)
        related = fetch_all("""
            SELECT serial_no, destination_id, place_name, locality_city, state_ut, category
            FROM destination_core
            WHERE is_active = 1 AND destination_id <> %s AND (state_ut = %s OR category = %s)
            ORDER BY (state_ut = %s) DESC, (category = %s) DESC, serial_no ASC, destination_id ASC
            LIMIT 3
        """, (destination_id, destination['state_ut'], destination['category'], destination['state_ut'], destination['category']))

        return render_template(
            'destinations/detail.html',
            destination=destination,
            trips=trips,
            is_saved=is_saved,
            related_destinations=related,
        )
    except DatabaseConnectionError as e:
        _safe_db_msg(e)
        return render_template('errors/db_unavailable.html'), 503


@catalog_login_required
def budget_compare():
    try:
        destinations = fetch_all("""
            SELECT DISTINCT c.serial_no, c.destination_id, c.place_name, c.locality_city, c.state_ut, c.category
            FROM destination_core c
            INNER JOIN budget_estimates b ON b.destination_id = c.destination_id
            WHERE c.is_active = 1
            ORDER BY c.serial_no ASC, c.destination_id ASC
        """)
        total_row = fetch_one("SELECT COUNT(*) AS c FROM destination_core WHERE is_active = 1")
        total_active_destinations = int(total_row['c']) if isinstance(total_row, dict) and 'c' in total_row else len(destinations)

        selected_dest = None
        estimates = []

        dest_raw = (request.args.get('destination_id') or '').strip()
        dest_id_int = None
        if dest_raw and dest_raw.isascii() and dest_raw.isdigit():
            parsed = int(dest_raw)
            if parsed > 0:
                dest_id_int = parsed

        if dest_id_int is not None:
            selected_dest = fetch_one("SELECT * FROM destination_core WHERE destination_id = %s AND is_active = 1", (dest_id_int,))
            if selected_dest:
                estimates = fetch_all("""
                    SELECT * FROM budget_estimates
                    WHERE destination_id = %s
                    ORDER BY estimated_total_budget_inr ASC
                """, (dest_id_int,))

        max_budget = max((float(e['estimated_total_budget_inr']) for e in estimates), default=0.0)

        return render_template(
            'budgets/compare.html',
            destinations=destinations,
            total_active_destinations=total_active_destinations,
            selected_dest=selected_dest,
            estimates=estimates,
            max_budget=max_budget,
        )
    except DatabaseConnectionError as e:
        _safe_db_msg(e)
        return render_template('errors/db_unavailable.html'), 503


@public_bp.route('/collections')
@catalog_login_required
def collections_index():
    try:
        rows = fetch_all("SELECT serial_no, destination_id, place_name, locality_city, state_ut, category FROM destination_core WHERE is_active = 1 ORDER BY serial_no ASC, destination_id ASC")
        by_id = {int(r['destination_id']): r for r in rows if isinstance(r, dict) and 'destination_id' in r}
        enriched = []
        for col in CURATED_COLLECTIONS:
            items = [by_id[i] for i in col['destination_ids'] if i in by_id]
            enriched.append({
                **col,
                'destinations': items,
                'count': len(items),
                'lead_destination_id': items[0]['destination_id'] if items else None,
            })
        return render_template('public/collections.html', collections=enriched)
    except DatabaseConnectionError as e:
        _safe_db_msg(e)
        return render_template('errors/db_unavailable.html'), 503


@public_bp.route('/collections/<slug>')
@catalog_login_required
def collection_detail(slug):
    col = get_collection_by_slug(slug)
    if not col:
        abort(404)
    try:
        ids = col['destination_ids']
        destinations = []
        if ids:
            placeholders = ', '.join(['%s'] * len(ids))
            destinations = fetch_all(f"""
                SELECT c.serial_no, c.destination_id, c.place_name, c.locality_city, c.district, c.state_ut, c.category,
                       d.description, d.best_time_to_visit,
                       EXISTS (SELECT 1 FROM budget_estimates b WHERE b.destination_id = c.destination_id) AS has_budget
                FROM destination_core c
                LEFT JOIN destination_details d ON c.destination_id = d.destination_id
                WHERE c.is_active = 1 AND c.destination_id IN ({placeholders})
                ORDER BY c.serial_no ASC, c.destination_id ASC
            """, tuple(ids))
        user = get_current_user()
        saved_ids = _get_saved_destination_ids(user)
        return render_template(
            'public/collection_detail.html',
            collection=col,
            destinations=destinations,
            saved_ids=saved_ids,
            other_collections=[c for c in CURATED_COLLECTIONS if c['slug'] != slug],
        )
    except DatabaseConnectionError as e:
        _safe_db_msg(e)
        return render_template('errors/db_unavailable.html'), 503


@public_bp.route('/privacy')
def privacy_policy():
    cfg = current_app.config
    privacy_info = {
        'hosting': cfg.get('PRIVACY_HOSTING_INFO') or 'the operator’s configured hosting environment',
        'db_provider': cfg.get('PRIVACY_DB_PROVIDER') or 'a managed MySQL database instance',
        'smtp_provider': cfg.get('PRIVACY_SMTP_PROVIDER') or 'the operator’s configured transactional email service',
        'log_retention': cfg.get('PRIVACY_LOG_RETENTION') or 'a limited period set by the site operator for security and troubleshooting',
        'backup_retention': cfg.get('PRIVACY_BACKUP_RETENTION') or 'rotated backup cycles maintained by the site operator',
        'contact_email': cfg.get('PRIVACY_CONTACT_EMAIL') or '',
    }
    return render_template('public/privacy.html', privacy_info=privacy_info)


@public_bp.route('/terms')
def terms_of_service():
    return render_template('public/terms.html')


@public_bp.route('/robots.txt')
def robots_txt():
    base = (current_app.config.get('APP_BASE_URL') or request.url_root).rstrip('/')
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /account",
        "Disallow: /trips",
        "Disallow: /admin",
        "Disallow: /manage",
        "Disallow: /auth/",
        "Disallow: /verify-email",
        "Disallow: /reset-password",
        f"Sitemap: {base}/sitemap.xml",
    ]
    return Response("\n".join(lines) + "\n", mimetype='text/plain')


@public_bp.route('/sitemap.xml')
def sitemap_xml():
    base = (current_app.config.get('APP_BASE_URL') or request.url_root).rstrip('/')
    today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    if current_app.config.get('LOGIN_REQUIRED_FOR_CATALOG', True):
        urls = [
            f"{base}/",
            f"{base}/privacy",
            f"{base}/terms",
        ]
    else:
        urls = [
            f"{base}/",
            f"{base}/discover",
            f"{base}/destinations",
            f"{base}/collections",
            f"{base}/budgets",
            f"{base}/privacy",
            f"{base}/terms",
        ]
        for col in CURATED_COLLECTIONS:
            urls.append(f"{base}/collections/{col['slug']}")
        try:
            rows = fetch_all("SELECT destination_id FROM destination_core WHERE is_active = 1 ORDER BY serial_no ASC, destination_id ASC")
            for r in rows:
                if isinstance(r, dict) and 'destination_id' in r:
                    urls.append(f"{base}/destinations/{r['destination_id']}")
        except Exception:
            pass

    from xml.sax.saxutils import escape as xml_escape
    xml_items = [
        f"  <url><loc>{xml_escape(u)}</loc><lastmod>{today}</lastmod></url>" for u in urls
    ]
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(xml_items)
        + "\n</urlset>\n"
    )
    return Response(xml, mimetype='application/xml')
