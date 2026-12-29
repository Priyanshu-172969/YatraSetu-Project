# YatraSetu V3 — Data Dictionary (10-Table MySQL 8.0+ / InnoDB Schema)

All tables use `ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci`.  
No destructive statements exist in `sql/schema.sql` or `sql/migrations/v3_001_multi_user_auth.sql`.

---

## 1. `destination_core` (Public Temple Heritage Catalog — 300 active + 76 inactive historical rows = 376 total in local MySQL; synchronised December 29, 2026 via `python import_data.py --apply --update-existing-details`)
| Column | Type | Null | Key / Constraint | Description |
|---|---|---|---|---|
| `destination_id` | `INT` | NO | PK, AUTO_INCREMENT | Permanent internal temple primary key (Phase 1: `15, 16, 20, 72, 81–146`; Phase 2: `147–216`; Phase 3: `217–286`; Phase 4: `287–376`; never renumbered) |
| `serial_no` | `INT` | YES | UNIQUE (`uq_destination_core_serial_no`), CHECK | Public sequential catalogue number (`1–70` Phase 1; `71–140` Phase 2; `141–210` Phase 3; `211–300` Phase 4; `NULL` allowed solely for `is_active = 0` archived rows) |
| `place_name` | `VARCHAR(150)` | NO | — | Official temple name |
| `locality_city` | `VARCHAR(150)` | NO | — | City or locality |
| `district` | `VARCHAR(100)` | NO | — | Administrative district |
| `state_ut` | `VARCHAR(100)` | NO | — | State/UT across Phases 1–4 (32 States/UTs represented across the 300-temple catalogue) |
| `category` | `VARCHAR(100)` | NO | — | Temple architectural/devotional category |
| `is_active` | `TINYINT(1)` | NO | Default `1`, indexed | Active flag (`1` = active Phases 1–4; `0` = archived out-of-scope / future phase) |
| `phase` | `VARCHAR(80)` | NO | Indexed with `is_active` | Geographical phase (`Phase 1` through `Phase 4: Miscellaneous & West Bengal`) |
| `region_group` | `VARCHAR(80)` | NO | Indexed with `is_active` | Regional grouping (`Northern India`, `Central India`, `Maharashtra`, `Andaman and Nicobar Islands`, `Northeast India`, `Southern India`, `West Bengal`, `Eastern India`, `Western India`) |
| `temple_tradition` | `VARCHAR(80)` | YES | Indexed | Religious/architectural tradition |
| `exclusion_reason` | `VARCHAR(500)` | YES | — | Archival explanation for `is_active = 0` legacy rows |

`CHECK (chk_active_serial_no)`: `is_active = 0 OR (serial_no IS NOT NULL AND serial_no >= 1)`.

## 2. `destination_details` (1:1 Companion — 300 rows in local MySQL; synced to Phase 6.1 on December 29, 2026: 160 inserted, 128 updated, 12 skipped, 0 rejected; Phase 6.4 CSV has 76 pending detail updates tested via rolled-back dry-run and applied only to `yatrasetu_test`)
- `destination_id` (`INT`, PK & FK → `destination_core.destination_id`, `ON DELETE CASCADE`)
- `description`, `best_time_to_visit`, `how_to_reach`, `major_attractions`, `entry_fee_text`, `opening_hours_text`, `primary_official_source_url`, `supporting_source_urls`, `local_languages`

## 3. `budget_estimates` (1:N — 9 preserved Phase 1 rows for IDs 15, 16, 20; 0 fabricated Phase 2–4 fares; unchanged during December 29, 2026 sync)
- Surrogate PK: `budget_id`; Natural candidate key: `UNIQUE (destination_id, starting_city)` (`uq_dest_start_city`)
- FK: `destination_id` → `destination_core.destination_id` (`ON DELETE CASCADE`)
- 8 cost components (`DECIMAL(10,2)`): `long_distance_round_trip_cost_inr`, `onward_transport_cost_inr`, `local_transport_cost_inr`, `accommodation_cost_inr`, `food_and_water_cost_inr`, `entry_and_mandatory_fees_inr`, `other_essential_cost_inr`, `contingency_cost_inr`
- Controlled derived column: `estimated_total_budget_inr` enforced to equal the exact 8-component sum via `CHECK (chk_budget_total_exact_sum)`
- Non-negativity and duration range checks (`chk_budget_non_negative`, `chk_budget_durations`)

## 4. `users` (New in V3 — Registered Traveller Accounts; 3 existing rows preserved during December 29, 2026 sync)
| Column | Type | Null | Key / Constraint | Description |
|---|---|---|---|---|
| `user_id` | `INT` | NO | PK, AUTO_INCREMENT | Traveller account identifier |
| `display_name` | `VARCHAR(120)` | NO | — | User's display name |
| `email` | `VARCHAR(255)` | NO | UNIQUE (`uq_users_email`) | Lowercased normalized email |
| `pending_email` | `VARCHAR(255)` | YES | — | Unverified email awaiting confirmation |
| `password_hash` | `VARCHAR(255)` | YES | — | Werkzeug scrypt/PBKDF2 hash (`NULL` for OAuth-only) |
| `email_verified` | `TINYINT(1)` | NO | Default `0`, indexed | Email verification flag |
| `is_active` | `TINYINT(1)` | NO | Default `1`, indexed | Account active flag |
| `terms_accepted_at` | `TIMESTAMP` | YES | — | Timestamp of Terms & Privacy acceptance |
| `avatar_url` | `VARCHAR(500)` | YES | — | Allowlisted HTTPS Google/GitHub avatar URL |
| `session_version` | `INT` | NO | Default `1`, CHECK ≥ 1 | Incremented on password reset/change/revoke-all |
| `created_at` / `updated_at` / `last_login_at` | `TIMESTAMP` | NO/NO/YES | — | Audit timestamps |

*Note:* Administrator access remains strictly separate and environment-configured (`ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`); registering in `users` never grants admin privileges.

## 5. `oauth_accounts` (New in V3 — External Provider Links)
- `oauth_id` (PK), `user_id` (FK → `users.user_id`, `ON DELETE CASCADE`)
- `provider` (`ENUM('google','github')`), `provider_user_id` (`VARCHAR(255)`), `provider_email` (`VARCHAR(255)`), `provider_email_verified` (`TINYINT(1)`)
- `UNIQUE (provider, provider_user_id)` (`uq_oauth_provider_uid`): prevents one provider identity mapping to two accounts
- `UNIQUE (user_id, provider)` (`uq_oauth_user_provider`): one link per provider per user
- Zero permanently stored OAuth access or refresh tokens

## 6. `auth_tokens` (New in V3 — Single-Use Hashed Tokens; 3 existing rows preserved during December 29, 2026 sync)
- `token_id` (PK), `user_id` (FK → `users.user_id`, `ON DELETE CASCADE`)
- `token_hash` (`CHAR(64)`, UNIQUE `uq_auth_token_hash`): SHA-256 hex digest only (never plaintext)
- `purpose` (`ENUM('email_verify','password_reset','email_change')`), `target_email` (`VARCHAR(255) NULL`)
- `expires_at` (`DATETIME`, indexed), `used_at` (`DATETIME NULL`)

## 7. `saved_destinations` (New in V3 — Bookmarks)
- `saved_id` (PK), `user_id` (FK → `users.user_id`, `ON DELETE CASCADE`), `destination_id` (FK → `destination_core.destination_id`, `ON DELETE CASCADE`), `created_at`
- `UNIQUE (user_id, destination_id)` (`uq_saved_user_dest`)

## 8. `trip_plans` (Updated Non-Destructively in V3)
- Adds nullable `user_id INT NULL` with index `idx_trip_plans_user_updated (user_id, updated_at)` and FK `fk_trip_owner` → `users.user_id` (`ON DELETE CASCADE`)
- `user_id IS NULL` is strictly reserved for pre-V3 unassigned legacy itineraries, visible exclusively inside the admin-only `/manage/legacy-trips` workspace
- `trip_name`, `starting_city`, `planned_duration_days` (`CHECK 1..90`), `notes`, `created_at`, `updated_at`

## 9. `trip_plan_destinations` (Ordered M:N Junction — preserved)
- `stop_id` (PK), `trip_id` (FK → `trip_plans`, `ON DELETE CASCADE`), `destination_id` (FK → `destination_core`, `ON DELETE RESTRICT`), `visit_order` (`UNIQUE (trip_id, visit_order)`), `planned_days` (`CHECK 1..30`), `stop_notes`

## 10. `rate_limits` (New in V3 — Shared Persistent Throttling)
- `bucket_key` (`CHAR(64)`, PK): SHA-256 digest of `action:scope` (zero raw emails or IP addresses persisted)
- `hit_count` (`INT`), `window_started_at` (`DATETIME`), `expires_at` (`DATETIME`, indexed)
