"""
tests/test_rate_limit_mysql.py - Live MySQL Integration Tests for Persistent Rate Limiter
Exercises the real SQL `INSERT ... ON DUPLICATE KEY UPDATE` path in `services/rate_limit.py`
with TESTING=False, RATE_LIMIT_ENABLED=True, and ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK=False.
Uses unique synthetic bucket keys and cleans them up after every test.
"""

import threading
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import db as real_db
from app import app
from services.rate_limit import (
    RateLimitUnavailableError,
    _bucket_key,
    check_and_consume,
    reset_limit,
)
from services.security import mask_ip
from tests.db_test_guard import require_isolated_test_db


class TestMaskIPHelper(unittest.TestCase):

    def test_mask_ip_ipv4_ipv6_and_invalid(self):
        self.assertEqual(mask_ip('203.0.113.42'), '203.0.113.0/24')
        self.assertEqual(mask_ip('2001:db8:abcd:1234::1'), '2001:db8:abcd::/48')
        self.assertEqual(mask_ip('not-an-ip'), 'unknown')
        self.assertEqual(mask_ip(''), 'unknown')


class TestMySQLRateLimiterIntegration(unittest.TestCase):

    def setUp(self):
        ok, msg = require_isolated_test_db(real_db)
        if not ok:
            self.skipTest(f"Isolated test MySQL unavailable for live rate-limiter integration tests: {msg}")

        self.tag = uuid.uuid4().hex[:12]
        self.action = f"rl_it_{self.tag}"
        self.created_keys = []

        self._prev_testing = app.config.get('TESTING')
        self._prev_enabled = app.config.get('RATE_LIMIT_ENABLED')
        self._prev_fallback = app.config.get('ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK')
        app.config['TESTING'] = False
        app.config['RATE_LIMIT_ENABLED'] = True
        app.config['ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK'] = False

    def tearDown(self):
        app.config['TESTING'] = self._prev_testing
        app.config['RATE_LIMIT_ENABLED'] = self._prev_enabled
        app.config['ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK'] = self._prev_fallback
        if self.created_keys:
            try:
                placeholders = ', '.join(['%s'] * len(self.created_keys))
                with real_db.get_db_cursor(commit=True) as cur:
                    cur.execute(
                        f"DELETE FROM rate_limits WHERE bucket_key IN ({placeholders})",
                        tuple(self.created_keys),
                    )
            except Exception:
                pass

    def _track_scope(self, scope):
        self.created_keys.append(_bucket_key(self.action, scope))
        return scope

    def _read_bucket(self, scope):
        key = _bucket_key(self.action, scope)
        with real_db.get_db_cursor(commit=False) as cur:
            cur.execute("SELECT hit_count, expires_at FROM rate_limits WHERE bucket_key = %s", (key,))
            return cur.fetchone()

    def test_create_increment_and_block_after_limit(self):
        scope = self._track_scope("basic")
        with app.app_context():
            self.assertTrue(check_and_consume(self.action, scope, limit=3, window_seconds=120))
            self.assertEqual(self._read_bucket(scope)['hit_count'], 1)

            self.assertTrue(check_and_consume(self.action, scope, limit=3, window_seconds=120))
            self.assertEqual(self._read_bucket(scope)['hit_count'], 2)

            self.assertTrue(check_and_consume(self.action, scope, limit=3, window_seconds=120))
            self.assertEqual(self._read_bucket(scope)['hit_count'], 3)

            self.assertFalse(check_and_consume(self.action, scope, limit=3, window_seconds=120))
            self.assertEqual(self._read_bucket(scope)['hit_count'], 4)

            reset_limit(self.action, scope)
            self.assertIsNone(self._read_bucket(scope))

    def test_expired_bucket_resets_cleanly(self):
        scope = self._track_scope("expired")
        key = _bucket_key(self.action, scope)
        past = (datetime.now(timezone.utc) - timedelta(seconds=30)).replace(tzinfo=None)

        with app.app_context():
            # Exhaust limit=2
            self.assertTrue(check_and_consume(self.action, scope, limit=2, window_seconds=60))
            self.assertTrue(check_and_consume(self.action, scope, limit=2, window_seconds=60))
            self.assertFalse(check_and_consume(self.action, scope, limit=2, window_seconds=60))

            # Backdate expires_at so the bucket is expired
            with real_db.get_db_cursor(commit=True) as cur:
                cur.execute("UPDATE rate_limits SET expires_at = %s WHERE bucket_key = %s", (past, key))

            # Next hit must reset counter to 1 and allow request
            self.assertTrue(check_and_consume(self.action, scope, limit=2, window_seconds=60))
            self.assertEqual(self._read_bucket(scope)['hit_count'], 1)

    def test_concurrent_requests_respect_exact_limit(self):
        scope = self._track_scope("concurrent")
        total_threads = 10
        limit = 4
        barrier = threading.Barrier(total_threads)
        results = []
        results_lock = threading.Lock()
        errors = []

        def worker():
            try:
                barrier.wait(timeout=5)
                with app.app_context():
                    allowed = check_and_consume(self.action, scope, limit=limit, window_seconds=120)
                with results_lock:
                    results.append(allowed)
            except Exception as exc:
                with results_lock:
                    errors.append(exc)

        threads = [threading.Thread(target=worker) for _ in range(total_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=15)

        self.assertEqual(errors, [], f"Unexpected errors in concurrent workers: {errors}")
        self.assertEqual(len(results), total_threads)
        self.assertEqual(sum(1 for r in results if r), limit, f"Expected exactly {limit} allowed, got {results}")
        self.assertEqual(self._read_bucket(scope)['hit_count'], total_threads)

    def test_fail_closed_when_mysql_unavailable(self):
        scope = self._track_scope("outage")
        with app.app_context(), \
             patch('services.rate_limit.get_db_cursor', side_effect=real_db.DatabaseConnectionError("down")):
            with self.assertRaises(RateLimitUnavailableError):
                check_and_consume(self.action, scope, limit=5, window_seconds=60)


if __name__ == '__main__':
    unittest.main()
