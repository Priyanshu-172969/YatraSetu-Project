"""
services/rate_limit.py - Persistent MySQL-Backed Sliding-Window Rate Limiter
Stores only SHA-256 hashed bucket keys (no raw emails or IP addresses retained in DB).
Falls back gracefully to process-local memory when MySQL is unavailable (e.g., unit tests
or DB outage), and preserves clear helper hooks for testing.
"""

import hashlib
import threading
import time
from datetime import datetime, timedelta, timezone
from flask import current_app
from db import DatabaseConnectionError, DatabaseQueryError
from services.db_proxy import get_db_cursor


_MEM_BUCKETS = {}
_MEM_LOCK = threading.Lock()


def _utc_now_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _bucket_key(action, scope):
    raw = f"{action}:{str(scope or 'unknown').strip().lower()}".encode('utf-8')
    return hashlib.sha256(raw).hexdigest()


def get_client_ip(request_obj, trusted_proxy_count=0):
    """
    Safely determines client IP without trusting arbitrary client-supplied X-Forwarded-For.
    Only reads X-Forwarded-For from the rightmost trusted proxy hop when TRUSTED_PROXY_COUNT > 0.
    """
    if trusted_proxy_count and trusted_proxy_count > 0:
        xff = request_obj.headers.get('X-Forwarded-For', '')
        if xff:
            parts = [p.strip() for p in xff.split(',') if p.strip()]
            if len(parts) >= trusted_proxy_count:
                return parts[-trusted_proxy_count]
            if parts:
                return parts[0]
    return request_obj.remote_addr or '0.0.0.0'


def _mem_check(key, limit, window_seconds, increment=False):
    now = time.time()
    with _MEM_LOCK:
        hits = [t for t in _MEM_BUCKETS.get(key, []) if now - t < window_seconds]
        allowed = len(hits) < limit
        if increment and allowed:
            hits.append(now)
        elif increment:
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
    Uses persistent MySQL `rate_limits` table when available; falls back to memory in tests/outage.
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
    except (DatabaseConnectionError, DatabaseQueryError, Exception):
        return _mem_check(key, limit, window_seconds, increment=True)


def is_allowed(action, scope, limit, window_seconds):
    """Checks limit without consuming a hit (useful before verifying credentials)."""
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
    except (DatabaseConnectionError, DatabaseQueryError, Exception):
        return _mem_check(key, limit, window_seconds, increment=False)


def record_hit(action, scope, window_seconds):
    """Records a failed attempt hit against a bucket."""
    if not current_app.config.get('RATE_LIMIT_ENABLED', True):
        return
    check_and_consume(action, scope, limit=10**9, window_seconds=window_seconds)


def reset_limit(action, scope):
    """Clears a bucket after successful authentication."""
    key = _bucket_key(action, scope)
    _mem_clear(key)
    if current_app.config.get('TESTING'):
        return
    try:
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("DELETE FROM rate_limits WHERE bucket_key = %s", (key,))
    except Exception:
        pass
