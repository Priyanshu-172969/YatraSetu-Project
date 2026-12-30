"""
blueprints/account.py - Authenticated Traveller Dashboard & Account Settings
Every query is strictly scoped to the authenticated user_id.
"""

import math
from datetime import datetime, timedelta, timezone
from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, session, url_for
from db import DatabaseConnectionError, escape_like
from services.auth_helpers import clear_user_session, ensure_csrf_token, get_current_user, has_recent_auth, record_recent_auth, user_login_required
from services.db_proxy import fetch_all, fetch_one, get_db_cursor
from services.email_service import (
    is_email_configured,
    send_email_async,
    send_email_change_verification,
    send_security_notice_email,
)
from services.oauth_service import is_github_configured, is_google_configured
from services.rate_limit import check_and_consume, get_client_ip, reset_limit
from services.security import (
    generate_secure_token,
    hash_password,
    is_valid_email,
    normalize_email,
    validate_password_strength,
    verify_password,
)


account_bp = Blueprint('account', __name__, url_prefix='/account')


def _utc_now_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@account_bp.route('')
@account_bp.route('/')
@user_login_required
def dashboard():
    user = get_current_user()
    uid = user['user_id']
    try:
        total_trips = fetch_one("SELECT COUNT(*) AS c FROM trip_plans WHERE user_id = %s", (uid,))['c']
        total_stops = fetch_one("""
            SELECT COUNT(s.stop_id) AS c
            FROM trip_plan_destinations s
            INNER JOIN trip_plans t ON s.trip_id = t.trip_id
            WHERE t.user_id = %s
        """, (uid,))['c']
        saved_count = fetch_one("""
            SELECT COUNT(*) AS c
            FROM saved_destinations sd
            INNER JOIN destination_core c ON sd.destination_id = c.destination_id
            WHERE sd.user_id = %s AND c.is_active = 1
        """, (uid,))['c']
        planned_days_total = fetch_one(
            "SELECT COALESCE(SUM(planned_duration_days), 0) AS c FROM trip_plans WHERE user_id = %s",
            (uid,)
        )['c']

        recent_trips = fetch_all("""
            SELECT t.trip_id, t.trip_name, t.starting_city, t.planned_duration_days,
                   t.created_at, t.updated_at, COUNT(s.stop_id) AS total_stops,
                   COALESCE(SUM(s.planned_days), 0) AS total_allocated_days
            FROM trip_plans t
            LEFT JOIN trip_plan_destinations s ON t.trip_id = s.trip_id
            WHERE t.user_id = %s
            GROUP BY t.trip_id, t.trip_name, t.starting_city, t.planned_duration_days, t.created_at, t.updated_at
            ORDER BY t.updated_at DESC, t.trip_id DESC
            LIMIT 4
        """, (uid,))

        saved_preview = fetch_all("""
            SELECT sd.saved_id, sd.created_at AS saved_at,
                   c.serial_no, c.destination_id, c.place_name, c.locality_city, c.state_ut, c.category
            FROM saved_destinations sd
            INNER JOIN destination_core c ON sd.destination_id = c.destination_id
            WHERE sd.user_id = %s AND c.is_active = 1
            ORDER BY sd.created_at DESC
            LIMIT 4
        """, (uid,))

        linked_providers = [
            r['provider'] for r in fetch_all(
                "SELECT provider FROM oauth_accounts WHERE user_id = %s",
                (uid,)
            )
        ]

        return render_template(
            'account/dashboard.html',
            account_user=user,
            stats={
                'total_trips': total_trips,
                'total_stops': total_stops,
                'saved_count': saved_count,
                'planned_days_total': planned_days_total,
            },
            recent_trips=recent_trips,
            saved_preview=saved_preview,
            linked_providers=linked_providers,
            email_configured=is_email_configured(),
        )
    except DatabaseConnectionError as e:
        current_app.logger.error("Account DB unavailable: %s", type(e).__name__)
        return render_template('errors/db_unavailable.html'), 503


@account_bp.route('/trips')
@user_login_required
def my_trips():
    user = get_current_user()
    uid = user['user_id']
    search_query = (request.args.get('q') or '').strip()[:120]
    selected_origin = (request.args.get('origin') or '').strip()[:100]
    try:
        page = max(1, int(request.args.get('page', 1)))
    except (ValueError, TypeError):
        page = 1
    per_page = 12

    try:
        where_clauses = ["t.user_id = %s"]
        params = [uid]
        if search_query:
            where_clauses.append("t.trip_name LIKE %s ESCAPE '\\\\'")
            params.append(f"%{escape_like(search_query)}%")
        if selected_origin:
            where_clauses.append("t.starting_city = %s")
            params.append(selected_origin)

        where_sql = "WHERE " + " AND ".join(where_clauses)
        count_row = fetch_one(f"SELECT COUNT(*) AS c FROM trip_plans t {where_sql}", params)
        total_matches = int(count_row['c']) if count_row and 'c' in count_row else 0
        total_pages = max(1, math.ceil(total_matches / per_page))
        if page > total_pages:
            page = total_pages
        offset = (page - 1) * per_page

        trips = fetch_all(f"""
            SELECT t.trip_id, t.trip_name, t.starting_city, t.planned_duration_days, t.notes,
                   t.created_at, t.updated_at, COUNT(s.stop_id) AS total_stops,
                   COALESCE(SUM(s.planned_days), 0) AS total_allocated_days
            FROM trip_plans t
            LEFT JOIN trip_plan_destinations s ON t.trip_id = s.trip_id
            {where_sql}
            GROUP BY t.trip_id, t.trip_name, t.starting_city, t.planned_duration_days, t.notes, t.created_at, t.updated_at
            ORDER BY t.updated_at DESC, t.trip_id DESC
            LIMIT %s OFFSET %s
        """, params + [per_page, offset])

        origins = [r['starting_city'] for r in fetch_all(
            "SELECT DISTINCT starting_city FROM budget_estimates ORDER BY starting_city ASC"
        )]
        return render_template(
            'account/trips.html',
            account_user=user,
            trips=trips,
            origins=origins,
            search_query=search_query,
            selected_origin=selected_origin,
            current_page=page,
            total_pages=total_pages,
            total_matches=total_matches,
        )
    except DatabaseConnectionError as e:
        current_app.logger.error("Account DB unavailable: %s", type(e).__name__)
        return render_template('errors/db_unavailable.html'), 503


@account_bp.route('/saved')
@user_login_required
def saved_places():
    user = get_current_user()
    uid = user['user_id']
    try:
        page = max(1, int(request.args.get('page', 1)))
    except (ValueError, TypeError):
        page = 1
    per_page = 12
    try:
        count_row = fetch_one("""
            SELECT COUNT(*) AS c
            FROM saved_destinations sd
            INNER JOIN destination_core c ON sd.destination_id = c.destination_id
            WHERE sd.user_id = %s AND c.is_active = 1
        """, (uid,))
        total_matches = int(count_row['c']) if count_row and 'c' in count_row else 0
        total_pages = max(1, math.ceil(total_matches / per_page))
        if page > total_pages:
            page = total_pages
        offset = (page - 1) * per_page

        saved = fetch_all("""
            SELECT sd.saved_id, sd.created_at AS saved_at,
                   c.serial_no, c.destination_id, c.place_name, c.locality_city, c.district, c.state_ut, c.category,
                   d.description,
                   EXISTS (SELECT 1 FROM budget_estimates b WHERE b.destination_id = c.destination_id) AS has_budget
            FROM saved_destinations sd
            INNER JOIN destination_core c ON sd.destination_id = c.destination_id
            LEFT JOIN destination_details d ON c.destination_id = d.destination_id
            WHERE sd.user_id = %s AND c.is_active = 1
            ORDER BY sd.created_at DESC
            LIMIT %s OFFSET %s
        """, (uid, per_page, offset))
        return render_template(
            'account/saved.html',
            account_user=user,
            saved=saved,
            current_page=page,
            total_pages=total_pages,
            total_matches=total_matches,
        )
    except DatabaseConnectionError as e:
        current_app.logger.error("Account DB unavailable: %s", type(e).__name__)
        return render_template('errors/db_unavailable.html'), 503


@account_bp.route('/saved/toggle/<int:destination_id>', methods=['POST'])
@user_login_required
def toggle_saved(destination_id):
    user = get_current_user()
    uid = user['user_id']
    wants_json = (
        request.headers.get('X-Requested-With') == 'fetch'
        or 'application/json' in (request.headers.get('Accept') or '')
    )

    try:
        dest = fetch_one("SELECT destination_id, place_name FROM destination_core WHERE destination_id = %s AND is_active = 1", (destination_id,))
        if not dest:
            if wants_json:
                return jsonify({'ok': False, 'error': 'Destination not found.'}), 404
            abort(404)

        with get_db_cursor(commit=True) as cursor:
            cursor.execute(
                "SELECT saved_id FROM saved_destinations WHERE user_id = %s AND destination_id = %s FOR UPDATE",
                (uid, destination_id)
            )
            existing = cursor.fetchone()
            if existing:
                cursor.execute(
                    "DELETE FROM saved_destinations WHERE saved_id = %s AND user_id = %s",
                    (existing['saved_id'], uid)
                )
                is_saved = False
            else:
                max_saved = int(current_app.config.get('MAX_SAVED_PER_USER', 200))
                cursor.execute("SELECT user_id FROM users WHERE user_id = %s FOR UPDATE", (uid,))
                cursor.fetchone()
                cursor.execute("SELECT COUNT(*) AS c FROM saved_destinations WHERE user_id = %s", (uid,))
                cur_saved = int(cursor.fetchone()['c'])
                if cur_saved >= max_saved:
                    msg = f"You have reached the maximum of {max_saved} saved destinations."
                    if wants_json:
                        return jsonify({'ok': False, 'error': msg}), 400
                    flash(msg, "warning")
                    return redirect(url_for('destination_detail', destination_id=destination_id))
                cursor.execute(
                    "INSERT INTO saved_destinations (user_id, destination_id) VALUES (%s, %s)",
                    (uid, destination_id)
                )
                is_saved = True
            cursor.execute("""
                SELECT COUNT(*) AS c
                FROM saved_destinations sd
                INNER JOIN destination_core c ON sd.destination_id = c.destination_id
                WHERE sd.user_id = %s AND c.is_active = 1
            """, (uid,))
            saved_count = cursor.fetchone()['c']

        if wants_json:
            return jsonify({
                'ok': True,
                'saved': is_saved,
                'destination_id': destination_id,
                'saved_count': saved_count,
                'message': f"{dest['place_name']} {'saved to' if is_saved else 'removed from'} your list.",
            })

        flash(
            f"{dest['place_name']} {'saved to' if is_saved else 'removed from'} your Saved Places.",
            "success"
        )
        next_target = request.form.get('next') or request.referrer or ''
        from services.security import is_safe_redirect_url
        if next_target.startswith('http'):
            # Only redirect if same origin path
            from urllib.parse import urlparse
            parsed = urlparse(next_target)
            path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
            if is_safe_redirect_url(path) and parsed.netloc == request.host:
                return redirect(path)
        elif is_safe_redirect_url(next_target):
            return redirect(next_target)
        return redirect(url_for('destination_detail', destination_id=destination_id))
    except DatabaseConnectionError:
        if wants_json:
            return jsonify({'ok': False, 'error': 'Database is temporarily unavailable.'}), 503
        flash("Database is temporarily unavailable. Please try again.", "error")
        return redirect(url_for('destination_detail', destination_id=destination_id))


def _pw_check_allowed(uid):
    client_ip = get_client_ip(request, int(current_app.config.get('TRUSTED_PROXY_COUNT', 0)))
    scope = f"{uid}:{client_ip}"
    return check_and_consume('pw_check', scope, limit=5, window_seconds=300), scope


@account_bp.route('/profile', methods=['GET', 'POST'])
@user_login_required
def profile():
    user = get_current_user()
    uid = user['user_id']
    errors = {}

    try:
        if request.method == 'POST':
            action = request.form.get('action', 'update_name')
            if action == 'update_name':
                display_name = (request.form.get('display_name') or '').strip()
                if len(display_name) < 2 or len(display_name) > 120:
                    errors['display_name'] = "Display name must be between 2 and 120 characters."
                else:
                    with get_db_cursor(commit=True) as cursor:
                        cursor.execute("UPDATE users SET display_name = %s WHERE user_id = %s", (display_name, uid))
                    flash("Profile name updated.", "success")
                    return redirect(url_for('account.profile'))

            elif action == 'reauth_password':
                current_pw = request.form.get('current_password') or ''
                if not user.get('has_password'):
                    flash("Use a connected sign-in provider to re-verify your identity.", "warning")
                    return redirect(url_for('account.profile'))
                allowed, rl_scope = _pw_check_allowed(uid)
                if not allowed:
                    flash("Too many incorrect password attempts. Please wait a few minutes and try again.", "error")
                    links = fetch_all(
                        "SELECT provider, provider_email, provider_email_verified, created_at FROM oauth_accounts WHERE user_id = %s",
                        (uid,)
                    )
                    return render_template(
                        'account/profile.html',
                        account_user=user,
                        linked_map={r['provider']: r for r in links},
                        google_configured=is_google_configured(),
                        github_configured=is_github_configured(),
                        email_configured=is_email_configured(),
                        has_recent_auth=has_recent_auth(),
                        errors={'reauth_password': 'Too many attempts. Wait a few minutes.'},
                    ), 429
                row = fetch_one("SELECT password_hash FROM users WHERE user_id = %s", (uid,))
                if not verify_password(row['password_hash'] if row else '', current_pw):
                    errors['reauth_password'] = "Current password is incorrect."
                else:
                    reset_limit('pw_check', rl_scope)
                    record_recent_auth()
                    flash("Identity re-verified for the next 10 minutes.", "success")
                    return redirect(url_for('account.profile'))

            elif action == 'change_email':
                new_email = normalize_email(request.form.get('new_email'))
                current_pw = request.form.get('current_password') or ''
                if not is_valid_email(new_email):
                    errors['new_email'] = "Enter a valid email address, like name@example.com."
                elif new_email == user['email']:
                    errors['new_email'] = "That is already your current email address."
                elif user.get('has_password'):
                    allowed, rl_scope = _pw_check_allowed(uid)
                    if not allowed:
                        flash("Too many incorrect password attempts. Please wait a few minutes and try again.", "error")
                        links = fetch_all(
                            "SELECT provider, provider_email, provider_email_verified, created_at FROM oauth_accounts WHERE user_id = %s",
                            (uid,)
                        )
                        return render_template(
                            'account/profile.html',
                            account_user=user,
                            linked_map={r['provider']: r for r in links},
                            google_configured=is_google_configured(),
                            github_configured=is_github_configured(),
                            email_configured=is_email_configured(),
                            has_recent_auth=has_recent_auth(),
                            errors={'current_password': 'Too many attempts. Wait a few minutes.'},
                        ), 429
                    row = fetch_one("SELECT password_hash FROM users WHERE user_id = %s", (uid,))
                    if not verify_password(row['password_hash'] if row else '', current_pw):
                        errors['current_password'] = "Current password is incorrect."
                    else:
                        reset_limit('pw_check', rl_scope)
                elif not has_recent_auth():
                    flash("For your security, please re-verify your identity with your connected provider before changing your email address.", "warning")
                    return redirect(url_for('account.profile'))

                if not errors:
                    if not is_email_configured():
                        flash("Email delivery is unavailable right now. Email changes require email verification.", "warning")
                        return redirect(url_for('account.profile'))
                    taken = fetch_one("SELECT user_id FROM users WHERE email = %s AND user_id <> %s", (new_email, uid))
                    if taken:
                        errors['new_email'] = "That email address cannot be used."
                    else:
                        hours = int(current_app.config.get('EMAIL_VERIFY_EXPIRY_HOURS', 24))
                        raw_token, digest = generate_secure_token(32)
                        expires_at = _utc_now_naive() + timedelta(hours=hours)
                        with get_db_cursor(commit=True) as cursor:
                            cursor.execute(
                                "UPDATE auth_tokens SET used_at = UTC_TIMESTAMP() "
                                "WHERE user_id = %s AND purpose = 'email_change' AND used_at IS NULL",
                                (uid,)
                            )
                            cursor.execute("""
                                INSERT INTO auth_tokens (user_id, token_hash, purpose, target_email, expires_at)
                                VALUES (%s, %s, 'email_change', %s, %s)
                            """, (uid, digest, new_email, expires_at))
                            cursor.execute("UPDATE users SET pending_email = %s WHERE user_id = %s", (new_email, uid))
                        base = (current_app.config.get('APP_BASE_URL') or request.url_root).rstrip('/')
                        verify_url = f"{base}{url_for('auth.verify_email_token', token=raw_token)}"
                        send_email_change_verification(new_email, user['display_name'], verify_url, expires_hours=hours)
                        flash("Verification link sent to your new email address. Your current email stays active until verified.", "info")
                        return redirect(url_for('account.profile'))

        links = fetch_all(
            "SELECT provider, provider_email, provider_email_verified, created_at FROM oauth_accounts WHERE user_id = %s",
            (uid,)
        )
        linked_map = {r['provider']: r for r in links}
        return render_template(
            'account/profile.html',
            account_user=user,
            linked_map=linked_map,
            google_configured=is_google_configured(),
            github_configured=is_github_configured(),
            email_configured=is_email_configured(),
            has_recent_auth=has_recent_auth(),
            errors=errors,
        )
    except DatabaseConnectionError as e:
        current_app.logger.error("Account DB unavailable: %s", type(e).__name__)
        return render_template('errors/db_unavailable.html'), 503


@account_bp.route('/security', methods=['GET', 'POST'])
@user_login_required
def security():
    user = get_current_user()
    uid = user['user_id']
    errors = {}

    try:
        if request.method == 'POST':
            action = request.form.get('action', 'change_password')
            if action == 'sign_out_others':
                with get_db_cursor(commit=True) as cursor:
                    cursor.execute(
                        "UPDATE users SET session_version = session_version + 1 WHERE user_id = %s",
                        (uid,)
                    )
                    cursor.execute("SELECT session_version FROM users WHERE user_id = %s", (uid,))
                    new_ver = cursor.fetchone()['session_version']
                session['user_session_version'] = int(new_ver)
                current_app.logger.info("Revoked other sessions user_id=%s", uid)
                flash("All other active sessions have been signed out.", "success")
                return redirect(url_for('account.security'))

            current_pw = request.form.get('current_password') or ''
            new_pw = request.form.get('new_password') or ''
            confirm_pw = request.form.get('confirm_password') or ''

            if user.get('has_password'):
                allowed, rl_scope = _pw_check_allowed(uid)
                if not allowed:
                    flash("Too many incorrect password attempts. Please wait a few minutes and try again.", "error")
                    linked_providers = [
                        r['provider'] for r in fetch_all("SELECT provider FROM oauth_accounts WHERE user_id = %s", (uid,))
                    ]
                    return render_template(
                        'account/security.html',
                        account_user=user,
                        linked_providers=linked_providers,
                        errors={'current_password': 'Too many attempts. Wait a few minutes.'},
                    ), 429
                row = fetch_one("SELECT password_hash FROM users WHERE user_id = %s", (uid,))
                if not verify_password(row['password_hash'] if row else '', current_pw):
                    errors['current_password'] = "Current password is incorrect."
                else:
                    reset_limit('pw_check', rl_scope)
            elif not has_recent_auth():
                flash("For your security, please re-verify your identity with your connected provider in Profile Settings before setting a password.", "warning")
                return redirect(url_for('account.profile'))

            ok, msg = validate_password_strength(new_pw, email=user['email'])
            if not ok:
                errors['new_password'] = msg
            if new_pw != confirm_pw:
                errors['confirm_password'] = "Password confirmation does not match."

            if not errors:
                new_hash = hash_password(new_pw)
                with get_db_cursor(commit=True) as cursor:
                    cursor.execute("""
                        UPDATE users
                        SET password_hash = %s, session_version = session_version + 1
                        WHERE user_id = %s
                    """, (new_hash, uid))
                    cursor.execute("SELECT session_version FROM users WHERE user_id = %s", (uid,))
                    new_ver = cursor.fetchone()['session_version']
                session['user_session_version'] = int(new_ver)
                base = (current_app.config.get('APP_BASE_URL') or request.url_root).rstrip('/')
                send_email_async(
                    current_app._get_current_object(),
                    send_security_notice_email,
                    user['email'],
                    user['display_name'],
                    "Your password was changed",
                    "Your YatraSetu password was updated and all other active sessions were signed out.",
                    f"{base}{url_for('account.security')}",
                )
                current_app.logger.info("Password updated user_id=%s", uid)
                flash("Password updated and all other sessions signed out.", "success")
                return redirect(url_for('account.security'))

        linked_providers = [
            r['provider'] for r in fetch_all("SELECT provider FROM oauth_accounts WHERE user_id = %s", (uid,))
        ]
        return render_template(
            'account/security.html',
            account_user=user,
            linked_providers=linked_providers,
            errors=errors,
        )
    except DatabaseConnectionError as e:
        current_app.logger.error("Account DB unavailable: %s", type(e).__name__)
        return render_template('errors/db_unavailable.html'), 503


@account_bp.route('/delete', methods=['POST'])
@user_login_required
def delete_account():
    user = get_current_user()
    uid = user['user_id']
    confirm_text = (request.form.get('confirm_delete') or '').strip()
    current_pw = request.form.get('current_password') or ''

    if confirm_text != 'DELETE':
        flash("Type DELETE in uppercase to confirm permanent account removal.", "error")
        return redirect(url_for('account.profile'))

    try:
        if user.get('has_password'):
            allowed, rl_scope = _pw_check_allowed(uid)
            if not allowed:
                flash("Too many incorrect password attempts. Please wait a few minutes and try again.", "error")
                return redirect(url_for('account.profile')), 429
            row = fetch_one("SELECT password_hash FROM users WHERE user_id = %s", (uid,))
            if not verify_password(row['password_hash'] if row else '', current_pw):
                flash("Incorrect password. Your account was not deleted.", "error")
                return redirect(url_for('account.profile'))
            reset_limit('pw_check', rl_scope)
        elif not has_recent_auth():
            flash("For your security, please re-verify your identity with your connected provider before permanently deleting your account.", "warning")
            return redirect(url_for('account.profile'))

        with get_db_cursor(commit=True) as cursor:
            # Explicit scoped deletes; legacy NULL-owner trips are never touched
            cursor.execute("DELETE FROM trip_plans WHERE user_id = %s", (uid,))
            cursor.execute("DELETE FROM saved_destinations WHERE user_id = %s", (uid,))
            cursor.execute("DELETE FROM oauth_accounts WHERE user_id = %s", (uid,))
            cursor.execute("DELETE FROM auth_tokens WHERE user_id = %s", (uid,))
            cursor.execute("DELETE FROM users WHERE user_id = %s", (uid,))

        clear_user_session()
        session.clear()
        ensure_csrf_token()
        current_app.logger.info("User deleted account user_id=%s", uid)
        flash("Your YatraSetu account and personal itineraries have been permanently deleted.", "success")
        return redirect(url_for('home'))
    except DatabaseConnectionError as e:
        current_app.logger.error("Account DB unavailable: %s", type(e).__name__)
        return render_template('errors/db_unavailable.html'), 503
    except Exception as exc:
        current_app.logger.error("Account deletion error user_id=%s: %s", uid, type(exc).__name__)
        flash("Could not delete your account right now. Please try again.", "error")
        return redirect(url_for('account.profile'))
