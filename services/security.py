"""
services/security.py - Security utilities for YatraSetu V3
Password policy & hashing, CSPRNG token generation/hashing, email normalization,
safe redirect/URL validation, avatar URL allowlist, and HTTP security headers.
"""

import hashlib
import hmac
import ipaddress
import re
import secrets
from urllib.parse import urlparse
from werkzeug.security import generate_password_hash, check_password_hash


_EMAIL_RE = re.compile(r'^[A-Za-z0-9.!#$%&\'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$')
_COMMON_WEAK_PASSWORDS = {
    'password', 'password1', 'password123', '12345678', '123456789',
    '1234567890', 'qwerty123', 'abc12345', 'letmein1', 'admin123',
    'yatrasetu', 'yatrasetu123', 'welcome1', 'iloveyou1', 'india123',
}
_ALLOWED_AVATAR_HOSTS = {
    'lh3.googleusercontent.com',
    'avatars.githubusercontent.com',
}


def normalize_email(raw_email):
    """Normalizes an email address to lowercase stripped form."""
    if not raw_email or not isinstance(raw_email, str):
        return ''
    return raw_email.strip().lower()


def is_valid_email(email):
    """Validates normalized email length and RFC-compatible basic syntax."""
    if not email or len(email) > 254:
        return False
    return bool(_EMAIL_RE.match(email))


def mask_email(email):
    """Returns a privacy-safe masked email string for logs (never raw PII)."""
    norm = normalize_email(email)
    if '@' not in norm:
        return '***'
    local, domain = norm.split('@', 1)
    prefix = local[:1] if local else '*'
    return f"{prefix}***@{domain}"


def mask_ip(raw_ip):
    """Truncates an IP address to a subnet prefix for privacy-minimized security logs."""
    try:
        addr = ipaddress.ip_address(str(raw_ip or '').strip())
        if addr.version == 4:
            net = ipaddress.ip_network(f"{addr}/24", strict=False)
            return str(net)
        net = ipaddress.ip_network(f"{addr}/48", strict=False)
        return str(net)
    except ValueError:
        return 'unknown'


def validate_password_strength(password, email=''):
    """
    Validates password against practical strength rules.
    Returns (ok: bool, message: str).
    """
    if not password or not isinstance(password, str):
        return False, "Enter a password with at least 8 characters, including a letter and a number."
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 128:
        return False, "Password must be 128 characters or fewer."
    if not re.search(r'[A-Za-z]', password) or not re.search(r'[0-9]', password):
        return False, "Password must include at least one letter and one number."
    lowered = password.strip().lower()
    if lowered in _COMMON_WEAK_PASSWORDS:
        return False, "Choose a less common password that is harder to guess."
    if email:
        local_part = normalize_email(email).split('@', 1)[0]
        if local_part and len(local_part) >= 4 and local_part in lowered:
            return False, "Password should not contain your email username."
    return True, ""


def hash_password(password):
    """Hashes a password using Werkzeug scrypt (with PBKDF2-SHA256 fallback)."""
    try:
        return generate_password_hash(password, method='scrypt')
    except (ValueError, TypeError):
        return generate_password_hash(password, method='pbkdf2:sha256:600000')


def verify_password(stored_hash, password):
    """Safely verifies a password against a stored Werkzeug hash."""
    if not stored_hash or not password or not isinstance(stored_hash, str):
        return False
    # Reject raw plaintext accidentally stored in place of a Werkzeug hash
    if not (stored_hash.startswith('scrypt:') or stored_hash.startswith('pbkdf2:')):
        return False
    try:
        return bool(check_password_hash(stored_hash, password))
    except Exception:
        return False


# Precomputed dummy hash for timing-equalized failed logins
DUMMY_PASSWORD_HASH = hash_password('YatraSetu-Timing-Dummy-9f8e7d6c!')


def generate_secure_token(nbytes=32):
    """Returns (raw_token_for_url, sha256_hex_digest_for_db)."""
    raw = secrets.token_urlsafe(nbytes)
    return raw, hash_token(raw)


def hash_token(raw_token):
    """Returns SHA-256 hex digest of a raw single-use auth token."""
    return hashlib.sha256(str(raw_token or '').encode('utf-8')).hexdigest()


def constant_time_equal(a, b):
    return hmac.compare_digest(str(a or '').encode('utf-8'), str(b or '').encode('utf-8'))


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


def is_valid_http_url(url_str):
    """Validates that a URL string uses http or https scheme with a valid network host."""
    if not url_str or not isinstance(url_str, str):
        return False
    try:
        parsed = urlparse(url_str.strip())
        return parsed.scheme in ('http', 'https') and bool(parsed.netloc)
    except Exception:
        return False


def sanitize_avatar_url(url_str):
    """Allows only HTTPS avatar URLs from known OAuth CDN hosts."""
    if not url_str or not isinstance(url_str, str):
        return None
    cleaned = url_str.strip()
    if len(cleaned) > 500:
        return None
    try:
        parsed = urlparse(cleaned)
        if parsed.scheme != 'https':
            return None
        host = (parsed.hostname or '').lower()
        if host not in _ALLOWED_AVATAR_HOSTS:
            return None
        return cleaned
    except Exception:
        return None


def apply_security_headers(response, is_sensitive=False, https_enabled=False):
    """Attaches defense-in-depth HTTP security headers to responses."""
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    response.headers.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=(), payment=()')
    response.headers.setdefault('Cross-Origin-Opener-Policy', 'same-origin')
    csp = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self'; "
        "img-src 'self' data: https://lh3.googleusercontent.com https://avatars.githubusercontent.com; "
        "font-src 'self'; "
        "connect-src 'self'; "
        "form-action 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "object-src 'none'"
    )
    response.headers.setdefault('Content-Security-Policy', csp)
    if https_enabled:
        response.headers.setdefault('Strict-Transport-Security', 'max-age=31536000; includeSubDomains')
    if is_sensitive:
        response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response.headers['Pragma'] = 'no-cache'
    return response
