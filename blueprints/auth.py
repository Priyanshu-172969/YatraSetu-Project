"""
blueprints/auth.py - Multi-User Authentication Blueprint for YatraSetu V3
Implements:
  1. Email & Password Registration, Verification, Resend, Login, Forgot/Reset Password
  2. Google OAuth 2.0 / OIDC via Authlib (PKCE S256 + state + verified email)
  3. GitHub OAuth via Authlib (state + private verified primary email)
  4. Authenticated Identity Linking & Unlinking (prevents hijacking & lockout)
  5. Persistent MySQL-backed Rate Limiting & Zero Account Enumeration
"""

import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from db import DatabaseConnectionError
from services.auth_helpers import (
    clear_user_session,
    ensure_csrf_token,
    get_current_user,
    has_recent_auth,
    record_recent_auth,
    start_user_session,
    user_login_required,
)
from services.db_proxy import fetch_one, get_db_cursor
from services.email_service import (
    is_email_configured,
    send_email_async,
    send_existing_account_notice,
    send_password_reset_email,
    send_security_notice_email,
    send_verification_email,
)
from services.oauth_service import (
    build_callback_url,
    extract_github_identity,
    extract_google_identity,
    is_github_configured,
    is_google_configured,
    oauth,
)
from services.rate_limit import check_and_consume, get_client_ip, reset_limit
from services.security import (
    DUMMY_PASSWORD_HASH,
    generate_secure_token,
    hash_password,
    hash_token,
    is_safe_redirect_url,
    is_valid_email,
    mask_email,
    mask_ip,
    normalize_email,
    validate_password_strength,
    verify_password,
)


auth_bp = Blueprint('auth', __name__)

_LINK_TTL_SECONDS = 300


def _utc_now_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _client_ip():
    return get_client_ip(request, int(current_app.config.get('TRUSTED_PROXY_COUNT', 0)))


def _abs_url(path):
    base = (current_app.config.get('APP_BASE_URL') or request.url_root).rstrip('/')
    return f"{base}{path}"


def _issue_auth_token(cursor, user_id, purpose, expires_delta, target_email=None):
    """Invalidates older unused tokens of the same purpose and stores SHA-256 hash only."""
    cursor.execute(
        "UPDATE auth_tokens SET used_at = UTC_TIMESTAMP() "
        "WHERE user_id = %s AND purpose = %s AND used_at IS NULL",
        (user_id, purpose)
    )
    raw_token, token_hash = generate_secure_token(32)
    expires_at = _utc_now_naive() + expires_delta
    cursor.execute("""
        INSERT INTO auth_tokens (user_id, token_hash, purpose, target_email, expires_at)
        VALUES (%s, %s, %s, %s, %s)
    """, (user_id, token_hash, purpose, target_email, expires_at))
    return raw_token


def _safe_next_from_request():
    raw = request.form.get('next', '') if request.method == 'POST' else request.args.get('next', '')
    return raw if is_safe_redirect_url(raw) else ''


def _oauth_context():
    return {
        'google_configured': is_google_configured(),
        'github_configured': is_github_configured(),
        'email_configured': is_email_configured(),
        'require_email_verification': bool(current_app.config.get('REQUIRE_EMAIL_VERIFICATION', True)),
    }


# ----------------------------------------------------------------------------
# Registration & Email Verification
# ----------------------------------------------------------------------------
@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if get_current_user():
        return redirect(url_for('account.dashboard'))

    safe_next = _safe_next_from_request()
    errors = {}
    form_values = {'display_name': '', 'email': '', 'accept_terms': False}

    if request.method == 'POST':
        client_ip = _client_ip()
        if not check_and_consume('register_ip', client_ip, limit=10, window_seconds=900):
            flash("Too many registration attempts from this address. Please wait a few minutes.", "error")
            return render_template('auth/register.html', errors=errors, form_values=form_values, next_url=safe_next, **_oauth_context()), 429

        display_name = (request.form.get('display_name') or '').strip()
        email = normalize_email(request.form.get('email'))
        password = request.form.get('password') or ''
        confirm_password = request.form.get('confirm_password') or ''
        accept_terms = (request.form.get('accept_terms') or '').lower() in ('on', '1', 'true', 'yes')

        form_values = {'display_name': display_name, 'email': email, 'accept_terms': accept_terms}

        if len(display_name) < 2 or len(display_name) > 120:
            errors['display_name'] = "Enter your full name (2 to 120 characters)."
        if not is_valid_email(email):
            errors['email'] = "Enter a valid email address, like name@example.com."
        pw_ok, pw_msg = validate_password_strength(password, email=email)
        if not pw_ok:
            errors['password'] = pw_msg
        if password != confirm_password:
            errors['confirm_password'] = "Password confirmation does not match."
        if not accept_terms:
            errors['accept_terms'] = "Accept the Terms of Service and Privacy Policy to create an account."

        if errors:
            return render_template('auth/register.html', errors=errors, form_values=form_values, next_url=safe_next, **_oauth_context()), 400

        try:
            if safe_next:
                session['pending_auth_next'] = safe_next
            # Equalize CPU hashing work between existing and new email registrations
            pw_hash = hash_password(password)
            app_obj = current_app._get_current_object()
            existing = fetch_one("SELECT user_id, display_name FROM users WHERE email = %s", (email,))
            if existing:
                # Zero account enumeration: same hashing work, async email notice, identical response
                current_app.logger.info("Duplicate registration attempt suppressed for email=%s", mask_email(email))
                login_url = _abs_url(url_for('auth.login', next=safe_next) if safe_next else url_for('auth.login'))
                reset_url = _abs_url(url_for('auth.forgot_password'))
                send_email_async(
                    app_obj,
                    send_existing_account_notice,
                    email,
                    existing.get('display_name') or 'Traveller',
                    login_url,
                    reset_url,
                )
                flash(
                    "Thank you. If this email address is eligible for registration, "
                    "please check your inbox for verification instructions.",
                    "info"
                )
                return redirect(url_for('auth.verify_email_notice'))

            verify_hours = int(current_app.config.get('EMAIL_VERIFY_EXPIRY_HOURS', 24))
            with get_db_cursor(commit=True) as cursor:
                cursor.execute("""
                    INSERT INTO users (display_name, email, password_hash, email_verified, is_active, terms_accepted_at, session_version)
                    VALUES (%s, %s, %s, 0, 1, UTC_TIMESTAMP(), 1)
                """, (display_name, email, pw_hash))
                user_id = cursor.lastrowid
                raw_token = _issue_auth_token(cursor, user_id, 'email_verify', timedelta(hours=verify_hours))

            current_app.logger.info("New user registered user_id=%s email=%s", user_id, mask_email(email))

            verify_path = (
                url_for('auth.verify_email_token', token=raw_token, next=safe_next)
                if safe_next else url_for('auth.verify_email_token', token=raw_token)
            )
            verify_url = _abs_url(verify_path)
            send_email_async(app_obj, send_verification_email, email, display_name, verify_url, expires_hours=verify_hours)

            # Identical external response across duplicate, new, unconfigured-SMTP, and failed-SMTP outcomes
            flash(
                "Thank you. If this email address is eligible for registration, "
                "please check your inbox for verification instructions.",
                "info"
            )

            return redirect(url_for('auth.verify_email_notice'))
        except DatabaseConnectionError:
            current_app.logger.error("Registration DB unavailable")
            return render_template('errors/db_unavailable.html'), 503
        except Exception as exc:
            current_app.logger.error("Registration failed: %s", type(exc).__name__)
            flash("An unexpected error occurred while creating your account. Please try again.", "error")
            return render_template('auth/register.html', errors=errors, form_values=form_values, next_url=safe_next, **_oauth_context()), 500

    return render_template('auth/register.html', errors=errors, form_values=form_values, next_url=safe_next, **_oauth_context())


@auth_bp.route('/verify-email')
def verify_email_notice():
    return render_template('auth/verify_email.html', **_oauth_context())


@auth_bp.route('/verify-email/<token>', methods=['GET', 'POST'])
def verify_email_token(token):
    if not token or len(token) < 20 or len(token) > 200:
        flash("That verification link is invalid or malformed.", "error")
        return redirect(url_for('auth.verify_email_notice'))

    digest = hash_token(token)
    if request.method == 'GET':
        # Read-only confirmation step protects single-use tokens from email link scanners/previews
        try:
            row = fetch_one("""
                SELECT purpose, expires_at, used_at
                FROM auth_tokens
                WHERE token_hash = %s AND purpose IN ('email_verify', 'email_change')
            """, (digest,))
            if not row or row['used_at'] is not None or row['expires_at'] <= _utc_now_naive():
                flash("This verification link is invalid, already used, or expired. Request a new link below.", "error")
                return redirect(url_for('auth.verify_email_notice'))
            raw_next = request.args.get('next', '') or session.get('pending_auth_next', '')
            safe_next = raw_next if is_safe_redirect_url(raw_next) else ''
            return render_template('auth/verify_email_confirm.html', token=token, purpose=row['purpose'], next_url=safe_next)
        except DatabaseConnectionError:
            current_app.logger.error("Email verification preview DB unavailable")
            return render_template('errors/db_unavailable.html'), 503

    try:
        raw_next = request.form.get('next', '') or session.pop('pending_auth_next', '')
        safe_next = raw_next if is_safe_redirect_url(raw_next) else ''
        session.pop('pending_auth_next', None)
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("""
                SELECT token_id, user_id, purpose, target_email, expires_at, used_at
                FROM auth_tokens
                WHERE token_hash = %s AND purpose IN ('email_verify', 'email_change')
                FOR UPDATE
            """, (digest,))
            row = cursor.fetchone()
            if not row or row['used_at'] is not None or row['expires_at'] <= _utc_now_naive():
                flash("This verification link is invalid, already used, or expired. Request a new link below.", "error")
                return redirect(url_for('auth.verify_email_notice'))

            cursor.execute(
                "UPDATE auth_tokens SET used_at = UTC_TIMESTAMP() "
                "WHERE token_id = %s AND used_at IS NULL AND expires_at > UTC_TIMESTAMP()",
                (row['token_id'],)
            )
            if cursor.rowcount != 1:
                flash("This verification link has already been used.", "error")
                return redirect(url_for('auth.verify_email_notice'))

            if row['purpose'] == 'email_change' and row.get('target_email'):
                new_email = normalize_email(row['target_email'])
                cursor.execute(
                    "SELECT email, display_name FROM users WHERE user_id = %s",
                    (row['user_id'],)
                )
                prev_user = cursor.fetchone()
                old_email = (prev_user.get('email') if isinstance(prev_user, dict) else '') or ''
                display_name = (prev_user.get('display_name') if isinstance(prev_user, dict) else '') or 'Traveller'
                cursor.execute(
                    "SELECT user_id FROM users WHERE email = %s AND user_id <> %s",
                    (new_email, row['user_id'])
                )
                if cursor.fetchone():
                    flash("That email address cannot be confirmed right now.", "error")
                    return redirect(url_for('account.profile') if get_current_user() else url_for('auth.login'))
                cursor.execute("""
                    UPDATE users
                    SET email = %s, pending_email = NULL, email_verified = 1, session_version = session_version + 1
                    WHERE user_id = %s
                """, (new_email, row['user_id']))
                cursor.execute("SELECT session_version FROM users WHERE user_id = %s", (row['user_id'],))
                ver_row = cursor.fetchone()
                if session.get('user_id') == row['user_id'] and isinstance(ver_row, dict) and ver_row.get('session_version'):
                    session['user_session_version'] = int(ver_row['session_version'])
                if old_email and old_email != new_email:
                    send_email_async(
                        current_app._get_current_object(),
                        send_security_notice_email,
                        old_email,
                        display_name,
                        "Your email address was changed",
                        "Your YatraSetu account email address was updated and all other active sessions were signed out.",
                        _abs_url(url_for('auth.forgot_password')),
                    )
                current_app.logger.info("Email change verified and other sessions revoked for user_id=%s", row['user_id'])
                flash("Your new email address has been verified and other sessions were signed out.", "success")
                return redirect(url_for('account.profile') if get_current_user() else url_for('auth.login'))

            cursor.execute("UPDATE users SET email_verified = 1 WHERE user_id = %s", (row['user_id'],))
            current_app.logger.info("Email verified for user_id=%s", row['user_id'])

        flash("Email verified! You can now sign in to your YatraSetu account.", "success")
        return redirect(url_for('auth.login', next=safe_next) if safe_next else url_for('auth.login'))
    except DatabaseConnectionError:
        current_app.logger.error("Email verification POST DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except Exception as exc:
        current_app.logger.error("Email verification error: %s", type(exc).__name__)
        flash("Unable to complete email verification right now. Please try again.", "error")
        return redirect(url_for('auth.verify_email_notice'))


@auth_bp.route('/verify-email/resend', methods=['POST'])
def resend_verification():
    client_ip = _client_ip()
    email = normalize_email(request.form.get('email'))

    ip_ok = check_and_consume('verify_resend_ip', client_ip, limit=5, window_seconds=900)
    email_ok = check_and_consume('verify_resend_email', email or 'blank', limit=3, window_seconds=900)
    if not ip_ok or not email_ok:
        flash("Too many verification requests. Please wait a few minutes before trying again.", "error")
        return redirect(url_for('auth.verify_email_notice'))

    if not is_valid_email(email):
        flash("Enter a valid email address, like name@example.com.", "error")
        return redirect(url_for('auth.verify_email_notice'))

    if not is_email_configured():
        flash("Email delivery is unavailable right now. No verification email was sent.", "warning")
        return redirect(url_for('auth.verify_email_notice'))

    try:
        user = fetch_one(
            "SELECT user_id, display_name, email, email_verified, is_active FROM users WHERE email = %s",
            (email,)
        )
        if user and user['is_active'] and not user['email_verified']:
            verify_hours = int(current_app.config.get('EMAIL_VERIFY_EXPIRY_HOURS', 24))
            with get_db_cursor(commit=True) as cursor:
                raw_token = _issue_auth_token(cursor, user['user_id'], 'email_verify', timedelta(hours=verify_hours))
            verify_url = _abs_url(url_for('auth.verify_email_token', token=raw_token))
            send_email_async(current_app._get_current_object(), send_verification_email, user['email'], user['display_name'], verify_url, expires_hours=verify_hours)
    except Exception as exc:
        current_app.logger.error("Resend verification error: %s", type(exc).__name__)

    # Always return identical non-enumerating message
    flash("If that email belongs to an unverified account, a fresh verification link has been sent.", "info")
    return redirect(url_for('auth.verify_email_notice'))


# ----------------------------------------------------------------------------
# Email & Password Login / Logout
# ----------------------------------------------------------------------------
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if get_current_user():
        return redirect(url_for('account.dashboard'))

    safe_next = _safe_next_from_request()
    submitted_email = ''

    if request.method == 'POST':
        client_ip = _client_ip()
        email = normalize_email(request.form.get('email'))
        password = request.form.get('password') or ''
        submitted_email = email

        ip_ok = check_and_consume('user_login_ip', client_ip, limit=20, window_seconds=300)
        email_ip_ok = True
        email_ok = True
        if email:
            email_ip_ok = check_and_consume('user_login_email_ip', f"{email}:{client_ip}", limit=6, window_seconds=300)
            email_ok = check_and_consume('user_login_email', email, limit=20, window_seconds=900)
        if not ip_ok or not email_ip_ok or not email_ok:
            current_app.logger.warning("User login rate limited for subnet=%s email=%s", mask_ip(client_ip), mask_email(email))
            flash("Too many failed sign-in attempts. Please wait a few minutes and try again.", "error")
            return render_template('auth/login.html', submitted_email=submitted_email, next_url=safe_next, **_oauth_context()), 429

        if not email or not password:
            flash("Enter both your email address and password.", "error")
            return render_template('auth/login.html', submitted_email=submitted_email, next_url=safe_next, **_oauth_context()), 400

        try:
            user = fetch_one("""
                SELECT user_id, display_name, email, password_hash, email_verified,
                       is_active, avatar_url, session_version
                FROM users
                WHERE email = %s
            """, (email,))
        except DatabaseConnectionError:
            current_app.logger.error("Login DB unavailable")
            return render_template('errors/db_unavailable.html'), 503

        if not user or not user.get('password_hash'):
            verify_password(DUMMY_PASSWORD_HASH, password)
            current_app.logger.warning("Failed user login email=%s subnet=%s", mask_email(email), mask_ip(client_ip))
            flash("Invalid email address or password.", "error")
            return render_template('auth/login.html', submitted_email=submitted_email, next_url=safe_next, **_oauth_context()), 401

        if not verify_password(user['password_hash'], password):
            current_app.logger.warning("Failed user login user_id=%s subnet=%s", user['user_id'], mask_ip(client_ip))
            flash("Invalid email address or password.", "error")
            return render_template('auth/login.html', submitted_email=submitted_email, next_url=safe_next, **_oauth_context()), 401

        if not user.get('is_active'):
            flash("This account is disabled. Contact the administrator for assistance.", "error")
            return render_template('auth/login.html', submitted_email=submitted_email, next_url=safe_next, **_oauth_context()), 403

        if current_app.config.get('REQUIRE_EMAIL_VERIFICATION', True) and not user.get('email_verified'):
            flash("Please verify your email address before signing in. You can request a new verification link.", "warning")
            return render_template('auth/verify_email.html', prefill_email=email, **_oauth_context()), 403

        reset_limit('user_login_email_ip', f"{email}:{client_ip}")
        reset_limit('user_login_email', email)

        try:
            with get_db_cursor(commit=True) as cursor:
                cursor.execute("UPDATE users SET last_login_at = UTC_TIMESTAMP() WHERE user_id = %s", (user['user_id'],))
        except Exception:
            pass

        start_user_session(user)
        current_app.logger.info("User login succeeded user_id=%s subnet=%s", user['user_id'], mask_ip(client_ip))
        flash(f"Welcome back, {user['display_name']}!", "success")
        return redirect(safe_next if safe_next else url_for('account.dashboard'))

    return render_template('auth/login.html', submitted_email=submitted_email, next_url=safe_next, **_oauth_context())


@auth_bp.route('/logout', methods=['POST'])
def logout():
    user_id = session.get('user_id')
    clear_user_session()
    session.clear()
    ensure_csrf_token()
    if user_id:
        current_app.logger.info("User logout succeeded user_id=%s", user_id)
        flash("You have been signed out.", "success")
    return redirect(url_for('home'))


# ----------------------------------------------------------------------------
# Forgot & Reset Password (Zero Enumeration)
# ----------------------------------------------------------------------------
@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        client_ip = _client_ip()
        email = normalize_email(request.form.get('email'))
        ip_ok = check_and_consume('pw_reset_ip', client_ip, limit=6, window_seconds=900)
        email_ok = check_and_consume('pw_reset_email', email or 'blank', limit=3, window_seconds=900)
        if not ip_ok or not email_ok:
            flash("Too many password reset requests. Please wait a few minutes.", "error")
            return render_template('auth/forgot_password.html', **_oauth_context()), 429

        if not is_valid_email(email):
            flash("Enter a valid email address, like name@example.com.", "error")
            return render_template('auth/forgot_password.html', **_oauth_context()), 400

        if not is_email_configured():
            flash(
                "Password reset emails are unavailable right now. Please try again later.",
                "warning"
            )
            return render_template('auth/forgot_password.html', **_oauth_context()), 503

        try:
            user = fetch_one(
                "SELECT user_id, display_name, email, is_active FROM users WHERE email = %s",
                (email,)
            )
            if user and user['is_active']:
                mins = int(current_app.config.get('PASSWORD_RESET_EXPIRY_MINUTES', 30))
                with get_db_cursor(commit=True) as cursor:
                    raw_token = _issue_auth_token(cursor, user['user_id'], 'password_reset', timedelta(minutes=mins))
                reset_url = _abs_url(url_for('auth.reset_password', token=raw_token))
                send_email_async(current_app._get_current_object(), send_password_reset_email, user['email'], user['display_name'], reset_url, expires_minutes=mins)
        except Exception as exc:
            current_app.logger.error("Forgot-password error: %s", type(exc).__name__)

        # Identical message regardless of whether email exists
        flash("If an account matches that email address, we have sent a password reset link.", "info")
        return redirect(url_for('auth.login'))

    return render_template('auth/forgot_password.html', **_oauth_context())


@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    if not token or len(token) < 20 or len(token) > 200:
        flash("That password reset link is invalid or malformed.", "error")
        return redirect(url_for('auth.forgot_password'))

    digest = hash_token(token)
    try:
        tok = fetch_one("""
            SELECT token_id, user_id, expires_at, used_at
            FROM auth_tokens
            WHERE token_hash = %s AND purpose = 'password_reset'
        """, (digest,))
        if not tok or tok['used_at'] is not None or tok['expires_at'] <= _utc_now_naive():
            flash("This password reset link is invalid, already used, or expired. Please request a new one.", "error")
            return redirect(url_for('auth.forgot_password'))

        if request.method == 'POST':
            password = request.form.get('password') or ''
            confirm_password = request.form.get('confirm_password') or ''
            user = fetch_one("SELECT user_id, display_name, email FROM users WHERE user_id = %s", (tok['user_id'],))
            errors = {}
            ok, msg = validate_password_strength(password, email=(user['email'] if user else ''))
            if not ok:
                errors['password'] = msg
            if password != confirm_password:
                errors['confirm_password'] = "Password confirmation does not match."
            if errors:
                return render_template('auth/reset_password.html', token=token, errors=errors), 400

            new_hash = hash_password(password)
            with get_db_cursor(commit=True) as cursor:
                cursor.execute(
                    "UPDATE auth_tokens SET used_at = UTC_TIMESTAMP() "
                    "WHERE token_id = %s AND used_at IS NULL AND expires_at > UTC_TIMESTAMP()",
                    (tok['token_id'],)
                )
                if cursor.rowcount != 1:
                    flash("This password reset link has already been used or expired.", "error")
                    return redirect(url_for('auth.forgot_password'))
                # Rotate session_version to invalidate all active sessions across devices
                cursor.execute("""
                    UPDATE users
                    SET password_hash = %s, session_version = session_version + 1, email_verified = 1
                    WHERE user_id = %s
                """, (new_hash, tok['user_id']))
                cursor.execute(
                    "UPDATE auth_tokens SET used_at = UTC_TIMESTAMP() "
                    "WHERE user_id = %s AND purpose = 'password_reset' AND used_at IS NULL",
                    (tok['user_id'],)
                )

            session.clear()
            ensure_csrf_token()
            if user and user.get('email'):
                send_email_async(
                    current_app._get_current_object(),
                    send_security_notice_email,
                    user['email'],
                    user.get('display_name') or 'Traveller',
                    "Your password was reset",
                    "Your YatraSetu password was just reset and all previous active sessions were signed out.",
                    _abs_url(url_for('auth.forgot_password')),
                )
            current_app.logger.info("Password reset completed for user_id=%s", tok['user_id'])
            flash("Password updated! All previous sessions were signed out. Please sign in with your new password.", "success")
            return redirect(url_for('auth.login'))

        return render_template('auth/reset_password.html', token=token, errors={})
    except DatabaseConnectionError:
        current_app.logger.error("Password reset DB unavailable")
        return render_template('errors/db_unavailable.html'), 503


# ----------------------------------------------------------------------------
# Google & GitHub OAuth Flows + Safe Identity Linking
# ----------------------------------------------------------------------------
_OAUTH_ERROR_MESSAGES = {
    'unavailable': "Single sign-on with {provider} is currently unavailable.",
    'cancelled': "{provider} authorization was cancelled or denied.",
    'verify_failed': "{provider} sign-in could not be verified. Please try again.",
    'unverified_email': (
        "Your {provider} account did not provide a verified email address. "
        "Verify your email with {provider} or sign up with Email & Password."
    ),
    'account_exists': (
        "An account already exists for this email address. For your security, "
        "sign in with your existing method first, then connect {provider} inside Profile Settings."
    ),
    'generic': "Authentication could not be completed. Please try again.",
}


@auth_bp.route('/auth/error')
def oauth_error():
    code = (request.args.get('code') or 'generic').strip().lower()
    provider = (request.args.get('provider') or '').strip().lower()
    if provider not in ('google', 'github'):
        provider = ''
    provider_label = provider.title() if provider else 'the identity provider'
    template_msg = _OAUTH_ERROR_MESSAGES.get(code, _OAUTH_ERROR_MESSAGES['generic'])
    reason = template_msg.format(provider=provider_label)
    return render_template('auth/oauth_error.html', reason=reason, provider=provider, **_oauth_context())


def _handle_oauth_identity(identity):
    """
    Processes a verified OAuth identity from Google or GitHub safely:
    1. Existing (provider, provider_user_id) -> sign in linked account (unless in conflicting link mode).
    2. Authenticated link mode -> attach provider to current logged-in user (never hijack another user).
    3. New sign-in -> require verified email, NEVER auto-link to an existing email account.
    """
    provider = identity['provider']
    provider_uid = identity['provider_user_id']
    email = identity['email']
    email_verified = bool(identity['email_verified'])
    display_name = identity['display_name']
    avatar_url = identity['avatar_url']

    link_uid = session.pop('oauth_link_user_id', None)
    link_started = session.pop('oauth_link_started_at', 0)
    reauth_uid = session.pop('oauth_reauth_user_id', None)
    reauth_started = session.pop('oauth_reauth_started_at', 0)
    pending_next = session.pop('oauth_pending_next', '')
    safe_next = pending_next if is_safe_redirect_url(pending_next) else ''

    is_linking = bool(
        link_uid
        and (time.time() - float(link_started or 0)) <= _LINK_TTL_SECONDS
    )
    is_reauth = bool(
        reauth_uid
        and (time.time() - float(reauth_started or 0)) <= _LINK_TTL_SECONDS
    )

    existing_link = fetch_one(
        "SELECT oauth_id, user_id FROM oauth_accounts WHERE provider = %s AND provider_user_id = %s",
        (provider, provider_uid)
    )

    if is_reauth:
        current_user = get_current_user()
        if not current_user or int(current_user['user_id']) != int(reauth_uid):
            flash("Your session expired during identity re-verification. Please sign in and try again.", "error")
            return redirect(url_for('auth.login'))
        if not existing_link or int(existing_link['user_id']) != int(current_user['user_id']):
            flash(f"Re-verification failed: that {provider.title()} account does not match your signed-in account.", "error")
            return redirect(url_for('account.profile'))
        record_recent_auth()
        current_app.logger.info("OAuth step-up re-authentication succeeded user_id=%s provider=%s", current_user['user_id'], provider)
        flash("Identity re-verified. You may now complete sensitive account actions for the next 10 minutes.", "success")
        return redirect(safe_next if safe_next else url_for('account.profile'))

    if is_linking:
        current_user = get_current_user()
        if not current_user or int(current_user['user_id']) != int(link_uid):
            flash("Your session expired while connecting your provider. Please sign in and try again.", "error")
            return redirect(url_for('auth.login'))

        if existing_link:
            if int(existing_link['user_id']) == int(current_user['user_id']):
                flash(f"Your {provider.title()} account is already connected.", "info")
                return redirect(url_for('account.profile'))
            flash(f"That {provider.title()} account is already connected to another YatraSetu user.", "error")
            return redirect(url_for('account.profile'))

        already_same_provider = fetch_one(
            "SELECT oauth_id FROM oauth_accounts WHERE user_id = %s AND provider = %s",
            (current_user['user_id'], provider)
        )
        if already_same_provider:
            flash(f"You already have a {provider.title()} account connected. Disconnect it first to switch.", "warning")
            return redirect(url_for('account.profile'))

        with get_db_cursor(commit=True) as cursor:
            cursor.execute("""
                INSERT INTO oauth_accounts (user_id, provider, provider_user_id, provider_email, provider_email_verified)
                VALUES (%s, %s, %s, %s, %s)
            """, (current_user['user_id'], provider, provider_uid, email or None, 1 if email_verified else 0))

        current_app.logger.info("OAuth provider linked user_id=%s provider=%s", current_user['user_id'], provider)
        flash(f"{provider.title()} account connected successfully.", "success")
        return redirect(url_for('account.profile'))

    # Sign-in / Sign-up flow
    if existing_link:
        user = fetch_one("""
            SELECT user_id, display_name, email, email_verified, is_active, avatar_url, session_version
            FROM users WHERE user_id = %s
        """, (existing_link['user_id'],))
        if not user or not user['is_active']:
            flash("This account is unavailable or disabled.", "error")
            return redirect(url_for('auth.login'))
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("UPDATE users SET last_login_at = UTC_TIMESTAMP() WHERE user_id = %s", (user['user_id'],))
            if email:
                cursor.execute(
                    "UPDATE oauth_accounts SET provider_email = %s, provider_email_verified = %s WHERE oauth_id = %s",
                    (email, 1 if email_verified else 0, existing_link['oauth_id'])
                )
        start_user_session(user)
        current_app.logger.info("OAuth login succeeded user_id=%s provider=%s", user['user_id'], provider)
        flash(f"Welcome back, {user['display_name']}!", "success")
        return redirect(safe_next if safe_next else url_for('account.dashboard'))

    # First-time OAuth sign-in: strict verified-email requirement & no unsafe auto-linking
    if not email or not email_verified:
        return redirect(url_for('auth.oauth_error', provider=provider, code='unverified_email'))

    existing_email_user = fetch_one("SELECT user_id FROM users WHERE email = %s", (email,))
    if existing_email_user:
        # NEVER auto-link across providers solely by email (prevents account hijack!)
        return redirect(url_for('auth.oauth_error', provider=provider, code='account_exists'))

    with get_db_cursor(commit=True) as cursor:
        cursor.execute("""
            INSERT INTO users (display_name, email, password_hash, email_verified, is_active, terms_accepted_at, avatar_url, session_version, last_login_at)
            VALUES (%s, %s, NULL, 1, 1, UTC_TIMESTAMP(), %s, 1, UTC_TIMESTAMP())
        """, (display_name, email, avatar_url))
        new_user_id = cursor.lastrowid
        cursor.execute("""
            INSERT INTO oauth_accounts (user_id, provider, provider_user_id, provider_email, provider_email_verified)
            VALUES (%s, %s, %s, %s, 1)
        """, (new_user_id, provider, provider_uid, email))

    new_user = {
        'user_id': new_user_id,
        'display_name': display_name,
        'email': email,
        'email_verified': 1,
        'is_active': 1,
        'avatar_url': avatar_url,
        'session_version': 1,
    }
    start_user_session(new_user)
    current_app.logger.info("OAuth signup succeeded user_id=%s provider=%s", new_user_id, provider)
    flash(f"Welcome to YatraSetu, {display_name}! Your account is ready.", "success")
    return redirect(safe_next if safe_next else url_for('account.dashboard'))


@auth_bp.route('/auth/google')
def google_login():
    if not is_google_configured():
        flash("Google sign-in is currently unavailable on this server.", "warning")
        return redirect(url_for('auth.login'))

    if not check_and_consume('oauth_init_ip', _client_ip(), limit=20, window_seconds=300):
        flash("Too many sign-in attempts. Please wait a few minutes.", "error")
        return redirect(url_for('auth.login'))

    safe_next = _safe_next_from_request()
    if safe_next:
        session['oauth_pending_next'] = safe_next
    client = oauth.create_client('google')
    return client.authorize_redirect(build_callback_url('google'))


@auth_bp.route('/auth/google/callback')
def google_callback():
    if not is_google_configured():
        return redirect(url_for('auth.oauth_error', provider='google', code='unavailable'))
    if request.args.get('error'):
        return redirect(url_for('auth.oauth_error', provider='google', code='cancelled'))
    try:
        client = oauth.create_client('google')
        token = client.authorize_access_token()
        identity = extract_google_identity(token)
        return _handle_oauth_identity(identity)
    except DatabaseConnectionError:
        current_app.logger.error("Google OAuth callback DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except Exception as exc:
        current_app.logger.warning("Google OAuth callback failed: %s", type(exc).__name__)
        return redirect(url_for('auth.oauth_error', provider='google', code='verify_failed'))


@auth_bp.route('/auth/github')
def github_login():
    if not is_github_configured():
        flash("GitHub sign-in is currently unavailable on this server.", "warning")
        return redirect(url_for('auth.login'))

    if not check_and_consume('oauth_init_ip', _client_ip(), limit=20, window_seconds=300):
        flash("Too many sign-in attempts. Please wait a few minutes.", "error")
        return redirect(url_for('auth.login'))

    safe_next = _safe_next_from_request()
    if safe_next:
        session['oauth_pending_next'] = safe_next
    client = oauth.create_client('github')
    return client.authorize_redirect(build_callback_url('github'))


@auth_bp.route('/auth/github/callback')
def github_callback():
    if not is_github_configured():
        return redirect(url_for('auth.oauth_error', provider='github', code='unavailable'))
    if request.args.get('error'):
        return redirect(url_for('auth.oauth_error', provider='github', code='cancelled'))
    try:
        client = oauth.create_client('github')
        token = client.authorize_access_token()
        identity = extract_github_identity(client, token)
        return _handle_oauth_identity(identity)
    except DatabaseConnectionError:
        current_app.logger.error("GitHub OAuth callback DB unavailable")
        return render_template('errors/db_unavailable.html'), 503
    except Exception as exc:
        current_app.logger.warning("GitHub OAuth callback failed: %s", type(exc).__name__)
        return redirect(url_for('auth.oauth_error', provider='github', code='verify_failed'))


@auth_bp.route('/auth/reauth/<provider>', methods=['POST'])
@user_login_required
def reauth_provider(provider):
    """Step-up OAuth re-verification for OAuth-only accounts before sensitive actions."""
    if provider not in ('google', 'github'):
        flash("Unsupported authentication provider.", "error")
        return redirect(url_for('account.profile'))
    configured = is_google_configured() if provider == 'google' else is_github_configured()
    if not configured:
        flash(f"{provider.title()} sign-in is currently unavailable on this server.", "warning")
        return redirect(url_for('account.profile'))

    user = get_current_user()
    if not check_and_consume('oauth_reauth_ip', _client_ip(), limit=10, window_seconds=300):
        flash("Too many re-verification attempts. Please wait a few minutes.", "error")
        return redirect(url_for('account.profile'))

    linked = fetch_one(
        "SELECT oauth_id FROM oauth_accounts WHERE user_id = %s AND provider = %s",
        (user['user_id'], provider)
    )
    if not linked:
        flash(f"No {provider.title()} account is linked to your profile.", "error")
        return redirect(url_for('account.profile'))

    session['oauth_reauth_user_id'] = int(user['user_id'])
    session['oauth_reauth_started_at'] = time.time()
    session['oauth_pending_next'] = url_for('account.profile')
    client = oauth.create_client(provider)
    return client.authorize_redirect(build_callback_url(provider))


@auth_bp.route('/auth/link/<provider>', methods=['POST'])
@user_login_required
def link_provider(provider):
    if provider not in ('google', 'github'):
        flash("Unsupported authentication provider.", "error")
        return redirect(url_for('account.profile'))
    configured = is_google_configured() if provider == 'google' else is_github_configured()
    if not configured:
        flash(f"{provider.title()} OAuth is not configured on this server.", "warning")
        return redirect(url_for('account.profile'))
    if not has_recent_auth():
        flash(f"Please re-verify your identity before connecting {provider.title()}.", "warning")
        return redirect(url_for('account.profile'))

    user = get_current_user()
    session['oauth_link_user_id'] = int(user['user_id'])
    session['oauth_link_started_at'] = time.time()
    client = oauth.create_client(provider)
    return client.authorize_redirect(build_callback_url(provider))


@auth_bp.route('/auth/unlink/<provider>', methods=['POST'])
@user_login_required
def unlink_provider(provider):
    if provider not in ('google', 'github'):
        flash("Unsupported authentication provider.", "error")
        return redirect(url_for('account.profile'))
    if not has_recent_auth():
        flash(f"Please re-verify your identity before disconnecting {provider.title()}.", "warning")
        return redirect(url_for('account.profile'))

    user = get_current_user()
    try:
        from services.db_proxy import fetch_all
        links = fetch_all("SELECT oauth_id, provider FROM oauth_accounts WHERE user_id = %s", (user['user_id'],))
        target = next((l for l in links if l['provider'] == provider), None)
        if not target:
            flash(f"No {provider.title()} account is currently connected.", "info")
            return redirect(url_for('account.profile'))

        other_links = [l for l in links if l['provider'] != provider]
        if not user.get('has_password') and len(other_links) == 0:
            flash(
                "You cannot disconnect your only sign-in method. Set a password in Security Settings first to avoid being locked out.",
                "error"
            )
            return redirect(url_for('account.profile'))

        with get_db_cursor(commit=True) as cursor:
            cursor.execute(
                "DELETE FROM oauth_accounts WHERE oauth_id = %s AND user_id = %s",
                (target['oauth_id'], user['user_id'])
            )
        current_app.logger.info("OAuth provider unlinked user_id=%s provider=%s", user['user_id'], provider)
        flash(f"{provider.title()} account disconnected.", "success")
    except Exception as exc:
        current_app.logger.error("Unlink provider error: %s", type(exc).__name__)
        flash("Could not disconnect that provider right now. Please try again.", "error")
    return redirect(url_for('account.profile'))
