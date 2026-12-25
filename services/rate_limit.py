"""
services/rate_limit.py - Persistent MySQL-Backed Sliding-Window Rate Limiter
Stores only SHA-256 hashed bucket keys (no raw emails or IP addresses retained in DB).
Hardened production behavior:
  - Validates forwarded IP addresses with `ipaddress.ip_address()` strictly when
    `TRUSTED_PROXY_COUNT > 0`. Ignores client-supplied `X-Forwarded-For` when 0.
  - Never silently degrades to process-local memory in production when MySQL fails.
    Raises `RateLimitUnavailableError` (mapped to HTTP 503) unless `TESTING=True`
    or `ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK=True` is explicitly enabled.
"""

import hashlib
import ipaddress
import threading
import time
from datetime import datetime, timedelta, timezone
from flask import current_app
from db import DatabaseConnectionError, DatabaseQueryError
from services.db_proxy import get_db_cursor


_MEM_BUCKETS = {}
_MEM_LOCK = threading.Lock()


class RateLimitUnavailableError(DatabaseConnectionError):
    """Raised when persistent rate-limit storage fails and memory fallback is disabled."""
    pass


def _utc_now_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _bucket_key(action, scope):
    raw = f"{action}:{str(scope or 'unknown').strip().lower()}".encode('utf-8')
    return hashlib.sha256(raw).hexdigest()


def _parse_valid_ip(candidate):
    try:
        return str(ipaddress.ip_address(str(candidate or '').strip()))
    except ValueError:
        return None


def get_client_ip(request_obj, trusted_proxy_count=0):
    """
    Safely determines client IP without trusting arbitrary client-supplied X-Forwarded-For.
    - When trusted_proxy_count <= 0, X-Forwarded-For is completely ignored.
    - When trusted_proxy_count > 0, selects the hop from the rightmost trusted boundary
      and validates it via ipaddress.ip_address(); invalid headers fall back to remote_addr.
    """
    remote_ip = _parse_valid_ip(request_obj.remote_addr) or '0.0.0.0'
    if trusted_proxy_count and trusted_proxy_count > 0:
        xff = request_obj.headers.get('X-Forwarded-For', '')
        if xff:
            raw_parts = [p.strip() for p in xff.split(',') if p.strip()]
            # Only accept well-formed IP entries when traversing proxy hops
            if len(raw_parts) >= trusted_proxy_count:
                hop_ip = _parse_valid_ip(raw_parts[-trusted_proxy_count])
                if hop_ip:
                    return hop_ip
    return remote_ip


def _allow_memory_fallback():
    return bool(
        current_app.config.get('TESTING')
        or (
            not current_app.config.get('IS_PRODUCTION')
            and current_app.config.get('ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK', False)
        )
    )


def _mem_check(key, limit, window_seconds, increment=False):
    now = time.time()
    with _MEM_LOCK:
        hits = [t for t in _MEM_BUCKETS.get(key, []) if now - t < window_seconds]
        allowed = len(hits) < limit
        if increment:
            hits.append(now)
        _MEM_BUCKETS[key] = hits
        return allowed


def _mem_clear(key):
    with _MEM_LOCK:
        _MEM_BUCKETS.pop(key, None)


def clear_memory_limits():
    with _MEM_LOCK:
        _MEM_BUCKETS.clear()


def check_and_consume(action, scope, limit, window_seconds):
    """
    Atomically checks whether (action, scope) is under `limit` hits inside `window_seconds`
    and records this hit. Returns True if allowed, False if rate-limited.
    Raises RateLimitUnavailableError when persistent throttling fails and fallback is forbidden.
    """
    if not current_app.config.get('RATE_LIMIT_ENABLED', True):
        return True

    key = _bucket_key(action, scope)
    if current_app.config.get('TESTING'):
        return _mem_check(key, limit, window_seconds, increment=True)

    now = _utc_now_naive()
    expires = now + timedelta(seconds=window_seconds)
    try:
        with get_db_cursor(commit=True) as cursor:
            cursor.execute(
                "SELECT hit_count, expires_at FROM rate_limits WHERE bucket_key = %s FOR UPDATE",
                (key,)
            )
            row = cursor.fetchone()
            if not row or row['expires_at'] <= now:
                cursor.execute("""
                    INSERT INTO rate_limits (bucket_key, hit_count, window_started_at, expires_at)
                    VALUES (%s, 1, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        hit_count = 1,
                        window_started_at = VALUES(window_started_at),
                        expires_at = VALUES(expires_at)
                """, (key, now, expires))
                return True

            current_hits = int(row['hit_count'])
            cursor.execute(
                "UPDATE rate_limits SET hit_count = hit_count + 1 WHERE bucket_key = %s",
                (key,)
            )
            # Periodic opportunistic pruning of expired rows (cheap indexed DELETE)
            if current_hits == 1:
                cursor.execute("DELETE FROM rate_limits WHERE expires_at < %s LIMIT 50", (now,))
            return current_hits < limit
    except (DatabaseConnectionError, DatabaseQueryError, Exception) as exc:
        current_app.logger.error(
            "Persistent rate limiter failure for action=%s: %s",
            action, type(exc).__name__
        )
        if _allow_memory_fallback():
            current_app.logger.warning("Using explicit dev/test in-memory rate-limit fallback for action=%s", action)
            return _mem_check(key, limit, window_seconds, increment=True)
        raise RateLimitUnavailableError("Rate limiting service temporarily unavailable.") from None


def is_allowed(action, scope, limit, window_seconds):
    """Checks limit without consuming a hit (fails closed with 503 if DB throttling is unavailable)."""
    if not current_app.config.get('RATE_LIMIT_ENABLED', True):
        return True

    key = _bucket_key(action, scope)
    if current_app.config.get('TESTING'):
        return _mem_check(key, limit, window_seconds, increment=False)

    now = _utc_now_naive()
    try:
        with get_db_cursor(commit=False) as cursor:
            cursor.execute(
                "SELECT hit_count, expires_at FROM rate_limits WHERE bucket_key = %s",
                (key,)
            )
            row = cursor.fetchone()
            if not row or row['expires_at'] <= now:
                return True
            return int(row['hit_count']) < limit
    except (DatabaseConnectionError, DatabaseQueryError, Exception) as exc:
        current_app.logger.error(
            "Persistent rate limiter check failed for action=%s: %s",
            action, type(exc).__name__
        )
        if _allow_memory_fallback():
            return _mem_check(key, limit, window_seconds, increment=False)
        raise RateLimitUnavailableError("Rate limiting service temporarily unavailable.") from None


def record_hit(action, scope, window_seconds):
    """Records a failed attempt hit against a bucket."""
    if not current_app.config.get('RATE_LIMIT_ENABLED', True):
        return
    try:
        check_and_consume(action, scope, limit=10**9, window_seconds=window_seconds)
    except RateLimitUnavailableError:
        current_app.logger.error("Could not record failed attempt hit for action=%s", action)


def reset_limit(action, scope):
    """Clears a bucket after successful authentication."""
    key = _bucket_key(action, scope)
    _mem_clear(key)
    if current_app.config.get('TESTING'):
        return
    try:
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("DELETE FROM rate_limits WHERE bucket_key = %s", (key,))
    except Exception as exc:
        current_app.logger.warning("Could not reset rate-limit bucket for action=%s: %s", action, type(exc).__name__)
