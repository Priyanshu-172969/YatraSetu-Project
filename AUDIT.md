# YatraSetu — Backend Security & Reliability Remediation Audit

- **Repository:** `Priyanshu-172969/YatraSetu-Project`
- **Branch:** `v2-complete-redesign` *(Note: "V3" refers to the current multi-user product milestone implemented on this branch, not a separate Git branch.)*
- **Latest Pushed Commit Audited:** `24dbe3172a66835245de8f5832d9e5d555b29646` (`Harden backend security, auth, rate limiting, config, and CI`)
- **Audit Date:** December 25, 2026
- **Current Working State:** Post-push CI remediation applied locally on `v2-complete-redesign` (uncommitted, awaiting owner review).

---

## 1. Overall Verdict

**Ready after remaining owner-side configuration** (pending push & green remote CI run for this patch).

Commit `24dbe3172a66835245de8f5832d9e5d555b29646` passed dependency installation, CSV validation, database initialization/migration, and **130/130 automated tests** in GitHub Actions, failing only on `pip-audit` for `certifi==2026.4.22` and `urllib3==2.7.0`. This local patch updates both packages to fixed versions (`certifi==2026.11.20`, `urllib3==2.8.1`), adds live MySQL integration tests for the real SQL rate limiter (including concurrency), and masks IP addresses in security logs to subnet prefixes.

> This audit does **not** claim "100% security" or formal compliance certification.

---

## 2. GitHub Actions CI Result (Commit `24dbe31`)

| CI Stage | Result | Notes |
| :--- | :--- | :--- |
| Dependency installation (`requirements-lock.txt`) | **PASSED** | Exact pinned versions installed cleanly |
| CSV validation (`import_data.py --validate-only`) | **PASSED** | 80 destinations, 80 details, 150 budgets |
| Database initialization & migration | **PASSED** | Isolated CI MySQL 8.0 service |
| Automated unit & integration tests | **PASSED** | 130 passed |
| Dependency audit (`pip-audit -r requirements-lock.txt`) | **FAILED** | 5 findings across `certifi==2026.4.22` (fix `2026.10.18`) and `urllib3==2.7.0` (fix `2.8.0`) |

### Post-Push Remediation Applied Locally
1. **Lockfile CVE remediation:** Updated [requirements-lock.txt](requirements-lock.txt) — `certifi==2026.4.22` → `2026.11.20` and `urllib3==2.7.0` → `2.8.1` (exact pinning preserved; no unrelated upgrades; `pip-audit` remains blocking in [.github/workflows/ci.yml](.github/workflows/ci.yml)).
2. **Real MySQL rate-limiter integration tests:** Added [tests/test_rate_limit_mysql.py](tests/test_rate_limit_mysql.py) executing the actual SQL path (`TESTING=False`, `RATE_LIMIT_ENABLED=True`, `ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK=False`) for bucket creation, increment, blocking at limit, expired-bucket reset, 10-thread concurrency, and fail-closed outage handling.
3. **Privacy-minimized IP logging:** Added `mask_ip()` in [services/security.py](services/security.py) (IPv4 `/24`, IPv6 `/48`) and applied it across [blueprints/auth.py](blueprints/auth.py), [blueprints/admin.py](blueprints/admin.py), and [services/auth_helpers.py](services/auth_helpers.py). Updated [templates/public/privacy.html](templates/public/privacy.html) to disclose truncated subnet IP logging explicitly while retaining `[OWNER TO CONFIRM]` placeholders.

---

## 3. Backend Architecture & Route Inventory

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

## 4. Security Remediations Summary (Commit `24dbe31` + Current Patch)

| Priority | Issue | Fix | File(s) |
| :--- | :--- | :--- | :--- |
| **Critical** | Weak `APP_ENV` / production startup checks | Strict `APP_ENV` validation, mandatory HTTPS `APP_BASE_URL`, `SESSION_COOKIE_SECURE`, non-root `MYSQL_USER`, SMTP when verification required, OAuth origin check, optional `MYSQL_SSL_CA` and `MYSQL_ADMIN_*`. | [config.py](config.py), [init_db.py](init_db.py), [migrate_db.py](migrate_db.py), [.env.example](.env.example) |
| **Critical** | Admin session had no credential-rotation invalidation or explicit age check | Keyed HMAC-SHA256 `admin_cred_fp` + bounded `admin_issued_at` validated by `is_admin_session_valid()`. | [services/auth_helpers.py](services/auth_helpers.py), [blueprints/admin.py](blueprints/admin.py), [app.py](app.py) |
| **Critical** | OAuth-only users lacked step-up verification | `auth_time` tracking (`REAUTH_MAX_AGE_SECONDS=600`), `POST /auth/reauth/<provider>`, server-side guards on delete/email-change/initial-password-set, minimal re-verify buttons. | [services/auth_helpers.py](services/auth_helpers.py), [blueprints/auth.py](blueprints/auth.py), [blueprints/account.py](blueprints/account.py), [templates/account/profile.html](templates/account/profile.html) |
| **Critical** | Non-atomic login rate limiting & upsert pattern | Atomic upfront `check_and_consume()` in `login()` and `admin_login()`, single MySQL `INSERT ... ON DUPLICATE KEY UPDATE`, plus live MySQL integration & concurrency tests. | [services/rate_limit.py](services/rate_limit.py), [blueprints/auth.py](blueprints/auth.py), [blueprints/admin.py](blueprints/admin.py), [tests/test_rate_limit_mysql.py](tests/test_rate_limit_mysql.py) |
| **High** | `pip-audit` failures on `certifi==2026.4.22` & `urllib3==2.7.0` | Upgraded lockfile pins to `certifi==2026.11.20` and `urllib3==2.8.1`. | [requirements-lock.txt](requirements-lock.txt), [.github/workflows/ci.yml](.github/workflows/ci.yml) |
| **High** | Shared-cache risk on personalized public pages | `Cache-Control: no-store, no-cache, must-revalidate, max-age=0` whenever `session.get('user_id')` or `session.get('is_admin')` is active (excluding `/static/`). | [app.py](app.py) |
| **High** | Rollback gap on non-MySQL exceptions; broad `Exception` catches in trips | Explicit `conn.rollback()` on any exception in `db.get_db_cursor()`; explicit `except DatabaseConnectionError:` returning `503` on trip mutations. | [db.py](db.py), [blueprints/trips.py](blueprints/trips.py) |
| **High** | Missing notes caps, per-user resource caps, and account pagination | `MAX_TRIP_NOTES_LENGTH=2000`, `MAX_STOP_NOTES_LENGTH=1000`, `FOR UPDATE` caps (`50` trips, `40` stops, `200` saved), and pagination (`per_page=12`) on `/account/trips` and `/account/saved`. | [config.py](config.py), [blueprints/trips.py](blueprints/trips.py), [blueprints/account.py](blueprints/account.py), [templates/account/trips.html](templates/account/trips.html), [templates/account/saved.html](templates/account/saved.html) |
| **Medium** | Raw IP addresses in auth/admin logs & incomplete privacy disclosures | Added `mask_ip()` subnet truncation (`/24` IPv4, `/48` IPv6) and updated Privacy Policy disclosures with `[OWNER TO CONFIRM]` placeholders. | [services/security.py](services/security.py), [blueprints/auth.py](blueprints/auth.py), [blueprints/admin.py](blueprints/admin.py), [services/auth_helpers.py](services/auth_helpers.py), [templates/public/privacy.html](templates/public/privacy.html) |

*Sequential integer IDs (`destination_id`, `trip_id`) are retained as an accepted low-severity design choice; all private resources enforce server-side `user_id` ownership checks (`404` on cross-user access).*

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
- `[x]` OAuth-only step-up re-authentication (`POST /auth/reauth/<provider>`, 10-min `auth_time` window).
- `[x]` Persistent MySQL-backed atomic rate limiting verified against live MySQL InnoDB (including concurrency & fail-closed outage tests).
- `[x]` Strict CSP (`script-src 'self'`, `style-src 'self'`, no `'unsafe-inline'`), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, `COOP`, and `no-store` on authenticated/personalized responses.
- `[x]` Server-side input length caps, per-user resource limits, and pagination on explorer, admin, My Trips, and Saved Places.
- `[x]` Transaction rollback on both MySQL and non-MySQL exceptions; generic `400`/`500`/`503` error templates.
- `[x]` Privacy-minimized security logging (`mask_email()`, `mask_ip()`, masked admin login user).
- `[x]` Pinned `requirements-lock.txt` updated (`certifi==2026.11.20`, `urllib3==2.8.1`) with blocking `pip-audit` in CI.
- `[ ]` Optional bot protection (e.g., Cloudflare Turnstile) on public auth forms (requires owner domain & keys).
- `[ ]` Complete `[OWNER TO CONFIRM]` placeholders in [templates/public/privacy.html](templates/public/privacy.html).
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

1. Review this local uncommitted patch on `v2-complete-redesign`, then approve committing & pushing to re-run GitHub Actions CI (confirming blocking `pip-audit` passes remotely).
2. Configure live production environment variables (`APP_ENV=production`, `FLASK_DEBUG=0`, persistent 64-char `SECRET_KEY`, `SESSION_COOKIE_SECURE=1`, HTTPS `APP_BASE_URL`, accurate `TRUSTED_PROXY_COUNT`).
3. Provision a non-`root` runtime MySQL user (`SELECT, INSERT, UPDATE, DELETE`) and separate `MYSQL_ADMIN_*` DDL credentials; configure `MYSQL_SSL_CA` if required by the database host.
4. Configure live `SMTP_*` and optional `GOOGLE_*` / `GITHUB_*` OAuth credentials with HTTPS callbacks matching `APP_BASE_URL`.
5. Replace `[OWNER TO CONFIRM]` placeholders in [templates/public/privacy.html](templates/public/privacy.html) with real hosting, processor, retention, and privacy contact details.
6. Verify live HTTP headers, confirm `/.env` and `/.git` are blocked, test a MySQL backup restore, and set up uptime/error alerting.
