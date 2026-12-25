# YatraSetu V3 — Backend Security & Reliability Remediation Audit

- **Repository:** `Priyanshu-172969/YatraSetu-Project`
- **Branch:** `v2-complete-redesign`
- **Base Commit Audited:** `cce8f13` (`Fix CI MySQL env vars, register enumeration, and docs`)
- **Audit Date:** December 25, 2026
- **Git State:** All remediations applied locally and uncommitted pending owner review (no branch created, no commit/push performed).

---

## 1. Overall Verdict

**Ready after remaining owner-side configuration.**

All confirmed application-code security and reliability gaps identified during the remediation pass have been fixed and covered by automated tests (**130/130 passed** including live local MySQL integration tests). Production deployment readiness still requires owner verification of live environment variables, dedicated least-privilege MySQL account, TLS/backup settings, SMTP/OAuth credentials, legal privacy placeholders, and live HTTP response headers on the deployed origin.

> This audit does **not** claim "100% security" or formal compliance certification.

---

## 2. Backend Architecture & Route Inventory

**Stack:** Python 3.13, Flask 3.1.3 Blueprints, MySQL 8.0+ InnoDB (`mysql-connector-python`), Werkzeug `scrypt`, Authlib (Google OIDC PKCE S256 & GitHub OAuth), SMTP TLS/SSL, Jinja2, session-bound CSRF (`hmac.compare_digest`), MySQL-backed sliding-window rate limiter (`rate_limits`).

| Route | Methods | Auth / Role | CSRF | Ownership / Scope |
| :--- | :--- | :--- | :--- | :--- |
| `/` | GET | Public (personalized if logged in) | N/A | Read-only catalog + own `saved_ids` |
| `/destinations` | GET | Public (personalized if logged in) | N/A | Paginated (`per_page=9`), parameterized |
| `/destinations/<id>` | GET | Public (personalized if logged in) | N/A | Own `trips` & `is_saved` only |
| `/budgets` | GET | Public | N/A | Read-only indicative estimates |
| `/collections`, `/collections/<slug>` | GET | Public (personalized if logged in) | N/A | Read-only curated catalog |
| `/privacy`, `/terms`, `/robots.txt`, `/sitemap.xml` | GET | Public | N/A | Informational / SEO |
| `/register` | GET, POST | Public | Yes | Rate-limited; zero-enumeration response |
| `/login` | GET, POST | Public | Yes | Atomic IP+email rate limit; `session.clear()` |
| `/logout` | POST | Session | Yes | Clears session & rotates CSRF |
| `/verify-email`, `/verify-email/<token>` | GET, POST | Public | Yes (POST) | GET preview; atomic single-use POST |
| `/verify-email/resend` | POST | Public | Yes | IP+email rate limit; non-enumerating |
| `/forgot-password`, `/reset-password/<token>` | GET, POST | Public | Yes | Non-enumerating; bumps `session_version` |
| `/auth/google`, `/auth/github` (+ callbacks) | GET | Public | OAuth state + PKCE | Verified email; no auto-link hijack |
| `/auth/link/<provider>`, `/auth/unlink/<provider>` | POST | `user_login_required` | Yes | Prevents hijacking & sole-login lockout |
| `/auth/reauth/<provider>` | POST | `user_login_required` | Yes | Step-up verification for OAuth-only users |
| `/account`, `/account/` | GET | `user_login_required` | N/A | Scoped to `user_id` |
| `/account/trips` | GET | `user_login_required` | N/A | Scoped to `user_id`; paginated (`per_page=12`) |
| `/account/saved` | GET | `user_login_required` | N/A | Scoped to `user_id`; paginated (`per_page=12`) |
| `/account/saved/toggle/<id>` | POST | `user_login_required` | Yes | `FOR UPDATE` + `MAX_SAVED_PER_USER` |
| `/account/profile` | GET, POST | `user_login_required` | Yes | Password or OAuth recent-auth for email change |
| `/account/security` | GET, POST | `user_login_required` | Yes | Password / recent-auth; bumps `session_version` |
| `/account/delete` | POST | `user_login_required` | Yes | Password or OAuth recent-auth + `DELETE` |
| `/trips` | GET | Guest preview / Traveller | N/A | Guests see overview only; users see own trips |
| `/trips/create` | POST | `user_login_required` | Yes | `MAX_TRIPS_PER_USER` (`FOR UPDATE`), notes cap |
| `/trips/<id>`, `/trips/<id>/edit`, `/trips/<id>/delete` | GET, POST | `user_login_required` | Yes (POST) | `WHERE trip_id=%s AND user_id=%s` (`404`) |
| `/trips/<id>/stops/add`, `/destinations/<id>/add-to-trip` | POST | `user_login_required` | Yes | `FOR UPDATE`, `MAX_STOPS_PER_TRIP`, notes cap |
| `/trips/<id>/stops/<sid>/update`, `/delete`, `/move/<dir>` | POST | `user_login_required` | Yes | Owner-scoped under `FOR UPDATE` |
| `/admin/login` | GET, POST | Separate admin | Yes | Atomic IP limit; stores `admin_cred_fp` + `admin_issued_at` |
| `/admin/logout` | POST | Separate admin | Yes | Clears admin session |
| `/manage/destinations` | GET | `admin_required` | N/A | Credential fp + bounded lifetime; paginated (`20`) |
| `/destinations/new`, `/<id>/edit`, `/<id>/delete` | GET, POST | `admin_required` | Yes (POST) | URL scheme validation; FK reference guard |
| `/manage/legacy-trips`, `/<id>/assign`, `/<id>/delete` | GET, POST | `admin_required` | Yes (POST) | `user_id IS NULL` only |

---

## 3. Confirmed Shortcomings & Changes Implemented

| Priority | Issue Found | Fix Implemented | File(s) Modified |
| :--- | :--- | :--- | :--- |
| **Critical** | `APP_ENV` typos silently fell back to `development`; `validate_production_config()` did not enforce HTTPS `APP_BASE_URL`, `SESSION_COOKIE_SECURE`, non-root `MYSQL_USER`, rate limiting, SMTP when verification required, or OAuth redirect origin. | Strict `APP_ENV` validation (`development`/`testing`/`production`), full production config enforcement, immutable secure production defaults, optional `MYSQL_SSL_CA` / `MYSQL_SSL_VERIFY_IDENTITY`, and optional `MYSQL_ADMIN_USER` / `MYSQL_ADMIN_PASSWORD` separation. | [config.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/config.py), [init_db.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/init_db.py), [migrate_db.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/migrate_db.py), [.env.example](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/.env.example) |
| **Critical** | Admin sessions had no credential-rotation invalidation or explicit issuance-age check. | Added keyed HMAC-SHA256 `admin_cred_fp` (`ADMIN_USERNAME` + `ADMIN_PASSWORD_HASH`) and bounded `admin_issued_at` (`ADMIN_SESSION_LIFETIME_HOURS`, default 2h) validated by `is_admin_session_valid()`. | [services/auth_helpers.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/services/auth_helpers.py), [blueprints/admin.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/blueprints/admin.py), [app.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/app.py) |
| **Critical** | OAuth-only users had no step-up verification before account deletion, email change, or initial password set. | Added `auth_time` tracking (`record_recent_auth` / `has_recent_auth`, 10-min default window), `POST /auth/reauth/<provider>` step-up OAuth re-verification, server-side guards on `/account/delete`, `change_email`, and initial password set, and minimal re-verify buttons on `profile.html`. | [services/auth_helpers.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/services/auth_helpers.py), [blueprints/auth.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/blueprints/auth.py), [blueprints/account.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/blueprints/account.py), [templates/account/profile.html](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/templates/account/profile.html) |
| **Critical** | `login()` and `admin_login()` checked `is_allowed()` before checking the password and called `record_hit()` after failure (concurrent race). First-hit insert in `rate_limit.py` had a select-then-upsert pattern. | Switched both login handlers to atomic upfront `check_and_consume()` with `reset_limit()` on success, and replaced select-then-upsert with a single atomic MySQL `INSERT ... ON DUPLICATE KEY UPDATE` using conditional `IF(expires_at <= ..., 1, hit_count + 1)`. | [services/rate_limit.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/services/rate_limit.py), [blueprints/auth.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/blueprints/auth.py), [blueprints/admin.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/blueprints/admin.py) |
| **High** | Authenticated public pages (`/`, `/destinations`, `/destinations/<id>`, `/collections`, `/budgets`) did not emit `no-store`, risking shared-cache leaks of personalized state. | Updated `after_request` to apply `Cache-Control: no-store, no-cache, must-revalidate, max-age=0` whenever `session.get('user_id')` or `session.get('is_admin')` is active (excluding `/static/`). | [app.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/app.py) |
| **High** | `db.get_db_cursor()` only called `conn.rollback()` on `MySQLError`, not on arbitrary Python exceptions; trip mutation routes caught `Exception` before `DatabaseConnectionError`. | Added explicit `conn.rollback()` on non-MySQL exceptions before re-raising; added explicit `except DatabaseConnectionError:` returning `503` across trip mutation routes. | [db.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/db.py), [blueprints/trips.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/blueprints/trips.py) |
| **High** | Missing server-side length caps for `notes`/`stop_notes`, no per-user resource caps (`trips`, `stops`, `saved`), and unbounded `/account/trips` and `/account/saved` queries. | Added `MAX_TRIP_NOTES_LENGTH=2000`, `MAX_STOP_NOTES_LENGTH=1000`, transactional `FOR UPDATE` caps (`MAX_TRIPS_PER_USER=50`, `MAX_STOPS_PER_TRIP=40`, `MAX_SAVED_PER_USER=200`, consuming `fetchone()` to avoid unread results), and server-side pagination (`per_page=12`) on `/account/trips` and `/account/saved`. | [config.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/config.py), [blueprints/trips.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/blueprints/trips.py), [blueprints/account.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/blueprints/account.py), [templates/account/trips.html](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/templates/account/trips.html), [templates/account/saved.html](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/templates/account/saved.html) |
| **High** | Unpinned dependency ranges and `continue-on-error: true` on `pip-audit` in CI. | Generated `requirements-lock.txt` with exact verified transitive versions (`Flask==3.1.3`, `Werkzeug==3.1.9`, `Authlib==1.10.0`, `cryptography==50.0.2`, etc.); updated CI to install from `requirements-lock.txt` and fail on `pip-audit` findings. | [requirements-lock.txt](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/requirements-lock.txt), [.github/workflows/ci.yml](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/.github/workflows/ci.yml) |
| **High** | Incomplete infrastructure/retention/contact disclosures in Privacy Policy; minor log/flash hygiene issues (`db_message=str(e)` passed in OAuth callbacks, env var names in OAuth unavailable flashes, unmasked failed admin username log). | Expanded Privacy Policy with honest `[OWNER TO CONFIRM: ...]` placeholders; removed `db_message=str(e)` and env var names from user flashes; masked failed admin login username in logs. | [templates/public/privacy.html](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/templates/public/privacy.html), [blueprints/auth.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/blueprints/auth.py), [blueprints/admin.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/blueprints/admin.py) |

*Note on sequential integer IDs:* `destination_id` and `trip_id` remain integer auto-increment keys. All private resources enforce server-side `user_id` ownership checks returning `404` on cross-user access; migrating to UUIDs is intentionally deferred as an accepted low-severity design choice to avoid risky schema churn.

*Note on CAPTCHA/Turnstile:* Not fabricated. Public registration and auth forms are protected by persistent MySQL sliding-window rate limiting; adding Cloudflare Turnstile requires owner domain/site-key provisioning.

---

## 4. Test Results

- **Local Suite:** `python -m unittest discover -s tests -q` → **Ran 130 tests in 21.200s — OK** (`0` failures, `0` errors, `0` skipped).
- Includes new regression suite [tests/test_security_remediation.py](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/tests/test_security_remediation.py) (12 tests covering production config, `get_db_cursor` rollback, admin credential fingerprint & lifetime expiry, OAuth-only step-up blocking & reauth refresh, personalized `no-store` caching, notes length cap, per-user trip cap, and account pagination).
- Live local MySQL integration test (`test_live_mysql_multi_user_end_to_end`) executed and passed, and caught a real `mysql-connector-python` unread-result bug on the new `FOR UPDATE` user lock queries (fixed immediately and re-verified green).
- **Remote GitHub Actions CI:** Not yet executed for these local uncommitted changes (previous commit `cce8f13` fixed `DB_*` → `MYSQL_*`).

---

## 5. Compatibility-Adjusted Security Checklist

Legend: `[x]` Satisfied with evidence · `[ ]` Open / needs work · `[N/A]` Not applicable · `[?]` Needs live env / owner confirmation

### Application & Code Security
- `[x]` Parameterized SQL queries across blueprints/services; zero string-interpolated user values.
- `[x]` Server-side CSRF validation (`hmac.compare_digest`) on all state-changing routes.
- `[x]` Werkzeug `scrypt` password hashing, dummy hash timing equalization, password strength policy.
- `[x]` Single-use SHA-256 hashed auth tokens with expiry and `GET` preview + `POST` consume.
- `[x]` Zero account enumeration on `/register` (including SMTP states), `/login`, `/verify-email/resend`, `/forgot-password`.
- `[x]` Independent admin auth (`is_admin` + `admin_role` + `admin_cred_fp` + bounded lifetime).
- `[x]` Strict `user_id` ownership isolation on all private trips, stops, saved places, and account routes (`404` on cross-user access).
- `[x]` OAuth-only step-up re-authentication (`POST /auth/reauth/<provider>`, 10-min `auth_time` window) for delete, email change, and initial password set.
- `[x]` Atomic MySQL-backed sliding-window rate limiting (fail-closed `503` outside testing/opt-in dev).
- `[x]` Strict CSP (`script-src 'self'`, `style-src 'self'`, no `'unsafe-inline'`), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, `COOP`, and `no-store` on authenticated/personalized responses.
- `[x]` Server-side input length caps, per-user resource limits, and pagination on explorer, admin, My Trips, and Saved Places.
- `[x]` Transaction rollback on both MySQL and non-MySQL exceptions; generic `400`/`500`/`503` error templates.
- `[x]` Pinned `requirements-lock.txt` and blocking `pip-audit` step in `.github/workflows/ci.yml`.
- `[ ]` Optional bot protection (e.g., Cloudflare Turnstile) on public auth forms (requires owner domain & keys).
- `[ ]` Complete `[OWNER TO CONFIRM]` placeholders in [templates/public/privacy.html](file:///c:/Users/Priyanshu/YatraSetu-FinalUpload/templates/public/privacy.html).
- `[N/A]` Payments/webhooks, subscriptions, AI memory, Firebase/Supabase rules, MongoDB, native mobile, user file uploads, team workspaces, ad/analytics pixels.

### Live Deployment & Owner Verification
- `[?]` `APP_ENV=production`, `FLASK_DEBUG=0`, strong persistent `SECRET_KEY`, `SESSION_COOKIE_SECURE=1`, HTTPS `APP_BASE_URL` on live host.
- `[?]` Dedicated least-privilege MySQL runtime user (non-`root`) and separate DDL account (`MYSQL_ADMIN_*`).
- `[?]` MySQL TLS (`MYSQL_SSL_CA` / `MYSQL_SSL_VERIFY_IDENTITY`) and private network exposure.
- `[?]` Verified `TRUSTED_PROXY_COUNT` matching the actual reverse proxy topology.
- `[?]` Live `SMTP_*` delivery verified end-to-end (verification, email change, password reset).
- `[?]` Live `GOOGLE_*` and `GITHUB_*` OAuth credentials and HTTPS callback URLs configured & tested.
- `[?]` Live HTTP headers, HSTS, and blocked public access to `/.env`, `/.git`, backups, and dumps.
- `[?]` Automated MySQL backups enabled and at least one restore test completed.
- `[?]` Uptime/error alerting and rollback runbook confirmed.

---

## 6. Owner-Side Actions Required

1. **Review & approve local diff** on `v2-complete-redesign` (then commit/push to run updated CI including blocking `pip-audit`).
2. **Production environment:** Set `APP_ENV=production`, `FLASK_DEBUG=0`, persistent 64-char `SECRET_KEY`, `SESSION_COOKIE_SECURE=1`, `APP_BASE_URL=https://<your-domain>`, and accurate `TRUSTED_PROXY_COUNT`.
3. **Database:** Provision a non-`root` runtime MySQL user (`SELECT, INSERT, UPDATE, DELETE`) for `MYSQL_USER`/`MYSQL_PASSWORD`; reserve `MYSQL_ADMIN_USER`/`MYSQL_ADMIN_PASSWORD` strictly for running `init_db.py`/`migrate_db.py`; configure `MYSQL_SSL_CA` if required by your DB host.
4. **Email & OAuth:** Configure `SMTP_*` (required in production when `REQUIRE_EMAIL_VERIFICATION=1`) and optional `GOOGLE_*`/`GITHUB_*` credentials with exact HTTPS callback URLs matching `APP_BASE_URL`.
5. **Privacy Policy:** Replace the `[OWNER TO CONFIRM: ...]` placeholders in `templates/public/privacy.html` with your real hosting provider, DB/SMTP processors, log/backup retention periods, and privacy contact email.
6. **Operations:** Verify live response headers (`curl -I`), confirm `/.env` and `/.git` return 404/403, test a MySQL backup restore, and configure uptime/error alerts.
