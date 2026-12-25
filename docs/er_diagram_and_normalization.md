# YatraSetu V3 — Entity-Relationship Diagram & Normalization Analysis

```mermaid
erDiagram
    destination_core ||--|| destination_details : "has 1:1 profile"
    destination_core ||--o{ budget_estimates : "has 3 origin routes"
    destination_core ||--o{ trip_plan_destinations : "referenced by"
    destination_core ||--o{ saved_destinations : "bookmarked in"
    users ||--o{ oauth_accounts : "links providers"
    users ||--o{ auth_tokens : "issues hashed tokens"
    users ||--o{ saved_destinations : "saves places"
    users ||--o{ trip_plans : "owns privately (nullable for legacy)"
    trip_plans ||--o{ trip_plan_destinations : "contains ordered stops"
```

## Architectural & Normalization Notes

1. **Controlled Derived Attribute (`budget_estimates.estimated_total_budget_inr`):** Stored for query simplicity and indexing while mathematically enforced equal to the sum of the eight component columns via MySQL 8 `CHECK` constraint (`chk_budget_total_exact_sum`) and importer validation. Because a derived value is stored, `budget_estimates` is intentionally **pragmatic BCNF/3NF with one CHECK-enforced derived column** rather than claiming pure redundancy-free 3NF.
2. **Legacy Trip Preservation (`trip_plans.user_id NULL`):** Pre-V3 itineraries carry no trustworthy ownership signal. Leaving `user_id` nullable prevents falsely attributing legacy rows to the first registered user. Application code enforces `WHERE user_id = %s` on every user-facing trip route and isolates `user_id IS NULL` rows strictly under `/manage/legacy-trips` (admin-only).
3. **Decoupled Identity Providers (`oauth_accounts`):** Separating external identities from `users` enables 0, 1, or 2 linked providers (`google`, `github`) per account, enforces `UNIQUE (provider, provider_user_id)` against account hijack, and keeps `users.password_hash` nullable for OAuth-only accounts.
4. **Dual Independent Authorization:** Traveller accounts live in `users`; site administration stays environment-configured (`ADMIN_USERNAME` + `ADMIN_PASSWORD_HASH`) so no signup or profile mutation can ever escalate into admin privileges.
5. **Hashed Ephemeral Secrets (`auth_tokens`, `rate_limits`):** Single-use verification/reset tokens and rate-limit bucket keys store SHA-256 digests only, avoiding plaintext tokens or raw PII retention.
