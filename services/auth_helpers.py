"""
services/auth_helpers.py - Independent User & Admin Session Management
Strictly separates registered traveller accounts (`user_id` + DB session_version)
from the protected administrator workspace (`is_admin` + `admin_role`).
"""

import hashlib
import hmac
import time
from functools import wraps
from urllib.parse import urlencode
from flask import current_app, flash, g, redirect, request, session, url_for, abort
from db import DatabaseConnectionError, DatabaseQueryError
from services.db_proxy import fetch_one
from services.security import is_safe_redirect_url, mask_ip


def ensure_csrf_token(sess=None):
    import secrets
    target = sess if sess is not None else session
    if '_csrf_token' not in target:
        target['_csrf_token'] = secrets.token_hex(32)
    return target['_csrf_token']


def compute_admin_fingerprint():
    """Returns a keyed HMAC-SHA256 fingerprint of current admin credentials."""
    username = (current_app.config.get('ADMIN_USERNAME') or '').strip()
    pw_hash = (current_app.config.get('ADMIN_PASSWORD_HASH') or '').strip()
    key = str(current_app.config.get('SECRET_KEY') or '').encode('utf-8')
    payload = f"{username}\n{pw_hash}".encode('utf-8')
    return hmac.new(key, payload, hashlib.sha256).hexdigest()


def clear_admin_session():
    """Clears administrator session state without touching unrelated data."""
    for key in ('is_admin', 'admin_role', 'admin_username', 'admin_cred_fp', 'admin_issued_at'):
        session.pop(key, None)


def is_admin_session_valid():
    """
    Validates admin session flags, bounded lifetime, and credential fingerprint.
    Changing ADMIN_USERNAME or ADMIN_PASSWORD_HASH immediately invalidates old admin sessions.
    """
    if not session.get('is_admin'):
        return False
    expected_fp = compute_admin_fingerprint()
    stored_fp = session.get('admin_cred_fp')
    if stored_fp:
        if not hmac.compare_digest(str(stored_fp).encode('utf-8'), str(expected_fp).encode('utf-8')):
            clear_admin_session()
            return False
    elif not current_app.config.get('TESTING'):
        clear_admin_session()
        return False

    issued_at = session.get('admin_issued_at')
    max_age = int(current_app.config.get('ADMIN_SESSION_LIFETIME_HOURS', 2)) * 3600
    if issued_at is not None:
        try:
            if (time.time() - float(issued_at)) > max_age:
                clear_admin_session()
                return False
        except (TypeError, ValueError):
            clear_admin_session()
            return False
    elif not current_app.config.get('TESTING'):
        clear_admin_session()
        return False
    return True


def record_recent_auth():
    """Records timestamp of the latest successful primary/step-up authentication."""
    session['auth_time'] = time.time()


def has_recent_auth(max_age_seconds=None):
    """Returns True if the user authenticated recently within the step-up window."""
    auth_time = session.get('auth_time')
    if auth_time is None:
        return False
    window = max_age_seconds if max_age_seconds is not None else int(current_app.config.get('REAUTH_MAX_AGE_SECONDS', 600))
    try:
        age = time.time() - float(auth_time)
        return 0 <= age <= window
    except (TypeError, ValueError):
        return False


def get_current_user(raise_on_db_error=False):
    """
    Loads and validates the authenticated traveller from session + DB.
    Checks is_active=1, session_version match, and REQUIRE_EMAIL_VERIFICATION.
    Distinguishes DB outages (DatabaseConnectionError -> HTTP 503 when
    raise_on_db_error=True) from invalid/expired/revoked/unverified sessions.
    Never grants auth when verification cannot complete.
    """
    if hasattr(g, '_ys_user_loaded'):
        if raise_on_db_error and getattr(g, '_ys_user_db_error', False):
            raise DatabaseConnectionError("Authentication storage temporarily unavailable.")
        return g._ys_current_user

    g._ys_user_loaded = True
    g._ys_current_user = None
    g._ys_user_db_error = False
    user_id = session.get('user_id')
    if not user_id:
        return None

    try:
        user = fetch_one("""
            SELECT user_id, display_name, email, pending_email, email_verified,
                   is_active, avatar_url, session_version, created_at, updated_at,
                   last_login_at, (password_hash IS NOT NULL) AS has_password
            FROM users
            WHERE user_id = %s
        """, (user_id,))
    except (DatabaseConnectionError, DatabaseQueryError) as exc:
        g._ys_user_db_error = True
        current_app.logger.error("Session verification DB failure for user_id=%s: %s", user_id, type(exc).__name__)
        if raise_on_db_error:
            raise DatabaseConnectionError("Authentication storage temporarily unavailable.") from None
        return None
    except Exception as exc:
        g._ys_user_db_error = True
        current_app.logger.error("Unexpected session verification failure: %s", type(exc).__name__)
        if raise_on_db_error:
            raise DatabaseConnectionError("Authentication storage temporarily unavailable.") from None
        return None

    sess_ver = session.get('user_session_version')
    if not user or not user.get('is_active') or user.get('session_version') != sess_ver:
        clear_user_session()
        return None

    # Enforce REQUIRE_EMAIL_VERIFICATION consistently on existing sessions as well as fresh logins
    if current_app.config.get('REQUIRE_EMAIL_VERIFICATION', True) and not user.get('email_verified'):
        clear_user_session()
        return None

    g._ys_current_user = user
    return user


def start_user_session(user_row):
    """Regenerates session completely and establishes an authenticated traveller session."""
    session.clear()
    session['user_id'] = int(user_row['user_id'])
    session['user_session_version'] = int(user_row.get('session_version') or 1)
    session['auth_time'] = time.time()
    session.permanent = True
    ensure_csrf_token()
    g._ys_user_loaded = True
    g._ys_current_user = user_row


def clear_user_session():
    """Clears user session state and rotates CSRF token."""
    for key in ('user_id', 'user_session_version', 'auth_time', 'oauth_link_user_id', 'oauth_link_started_at', 'oauth_reauth_user_id', 'oauth_reauth_started_at', 'oauth_pending_next'):
        session.pop(key, None)
    g._ys_user_loaded = True
    g._ys_current_user = None


def user_login_required(view_func):
    """
    Requires an active authenticated traveller session.
    - GET/HEAD redirects to /login with safe internal `next` target.
    - State-changing requests fail closed with HTTP 401.
    Never grants access to admin-only sessions without a traveller account.
    """
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        user = get_current_user(raise_on_db_error=True)
        if not user:
            if request.method in ('GET', 'HEAD'):
                raw_next = request.full_path.rstrip('?') if request.query_string else request.path
                safe_next = raw_next if is_safe_redirect_url(raw_next) else ''
                flash("Please sign in to access your personal itineraries and account.", "info")
                if safe_next:
                    return redirect(url_for('auth.login') + '?' + urlencode({'next': safe_next}))
                return redirect(url_for('auth.login'))
            abort(401)
        return view_func(*args, **kwargs)
    return wrapped


def catalog_login_required(view_func):
    """
    Gates catalog browsing routes when LOGIN_REQUIRED_FOR_CATALOG is enabled.
    Allows through:
      - Anyone when LOGIN_REQUIRED_FOR_CATALOG is False
      - Signed-in travellers (valid user_id + session_version)
      - Valid administrator sessions (is_admin_session_valid())
    DB failures propagate as HTTP 503 and never grant access.
    """
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not current_app.config.get('LOGIN_REQUIRED_FOR_CATALOG', True):
            return view_func(*args, **kwargs)
        user = get_current_user(raise_on_db_error=True)
        if user or is_admin_session_valid():
            return view_func(*args, **kwargs)
        if request.method in ('GET', 'HEAD'):
            raw_next = request.full_path.rstrip('?') if request.query_string else request.path
            safe_next = raw_next if is_safe_redirect_url(raw_next) else ''
            flash("Sign in to explore YatraSetu.", "info")
            if safe_next:
                return redirect(url_for('auth.login') + '?' + urlencode({'next': safe_next}))
            return redirect(url_for('auth.login'))
        abort(401)
    return wrapped


def role_required(*allowed_roles):
    """
    Modular administrator authorization decorator.
    Strictly checks `is_admin` and `admin_role` — never satisfied by a normal user account.
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if not is_admin_session_valid():
                current_app.logger.warning(
                    "Unauthorized administrative access attempt to %s %s from subnet=%s",
                    request.method, request.path, mask_ip(request.remote_addr)
                )
                if request.method in ('GET', 'HEAD'):
                    flash("Please sign in as an administrator to access destination management.", "error")
                    next_target = request.path if is_safe_redirect_url(request.path) else ''
                    return redirect(url_for('admin_login', next=next_target) if next_target else url_for('admin_login'))
                abort(401)

            current_role = session.get('admin_role', '')
            if allowed_roles and current_role not in allowed_roles:
                current_app.logger.warning(
                    "Forbidden administrative access for user '%s' (role='%s') on %s",
                    session.get('admin_username', ''), current_role, request.path
                )
                abort(403)
            return view_func(*args, **kwargs)
        return wrapped
    return decorator


def admin_required(view_func):
    return role_required('admin')(view_func)


def is_admin_configured():
    username = (current_app.config.get('ADMIN_USERNAME') or '').strip()
    pw_hash = (current_app.config.get('ADMIN_PASSWORD_HASH') or '').strip()
    return bool(username and pw_hash)
