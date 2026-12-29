# YatraSetu — Phase 6.4: Comprehensive Research Closure, Image Quality, Product Readiness & Final Technical Audit

- **Execution date:** `2026-12-29`
- **Repository:** `Priyanshu-172969/YatraSetu-Project`
- **Branch:** `v2-complete-redesign` (base pushed commit: `d1fdf8ecd7cf43a92df27016a92e299695bc96ff`; Phase 6.3 GitHub Actions CI run: `52508406562` — `success`)
- **Working-tree state:** Local, **uncommitted & unpushed** per strict Phase 6.4 rules. Pre-existing unstaged ` D AUDIT.md` left untouched.
- **Database state:** Local `yatrasetu_db` remains **100% unchanged** at the December 29, 2026 Phase 6.1 sync baseline (verified by `COUNT(*)`, `CHECKSUM TABLE`, and `AUTO_INCREMENT = 999002`). Updated Phase 6.4 CSVs were applied solely to isolated `yatrasetu_test`.
- **Active catalogue:** **300** temples (`serial_no` `1–300`, unchanged `destination_id`s, `76` inactive historical records preserved; `0` temples added or deleted).

---

## 1. Executive Summary

Phase 6.4 executed end-to-end quality closure across the existing 300-temple catalogue, images, sources, historical caveats, visitor policies, frontend SEO/copy, test isolation, headless browser QA, and dependency security without altering schema, adding temples, modifying `yatrasetu_db`, committing, or pushing.

Key outcomes:
- Caught and **replaced a confirmed wrong-temple active photograph** (`ID 82` Banke Bihari Temple — old active photo showed the lintel `ठाकुर श्री राधास्नेहबिहारी`, a different nearby temple).
- Upgraded **6 additional active photographs** (`20, 91, 196, 202, 300, 371`), regenerating all `400px`/`800px` WebP variants and reconciling all 300 records into 5 mutually exclusive buckets (`213 + 51 + 15 + 4 + 17 = 300`).
- **Removed a hijacked/parked external domain** (`https://kukke.org/` redirecting to `https://jeniuscloud.id/`) from `ID 243` (Kukke Subramanya Temple).
- **Caught an upstream government website error** on Odisha Tourism (`https://odishatourism.gov.in/en/places/parasurameswar-temple` serves *Ananta Basudeba Temple* content) and refused to attach it to `ID 329` (Parasurameswar).
- Improved **76 `destination_details` CSV records** with verified live `HTTP 200` / Firecrawl-checked sources, disputed caveats, enriched descriptions, and dated `2026-12-29` visitor policies.
- Added `{% block robots %}` and `<meta name="robots" content="noindex, nofollow">` across **26** restricted, auth, admin, trip, management, and error templates; fixed stale `"wildlife parks, and coastal escapes"` copy in `templates/landing.html`.
- Hardened `tests/db_test_guard.py` (`^yatrasetu_(?:test|ci)(?:_[a-z0-9_]+)?$` + `APP_ENV=testing` check).
- Verified **`59` headless Chrome CDP checks across 7 viewports** (`0` overflow, `0` console errors, `0` CSP violations, `0` robots issues), **`191` automated tests** (`190 passed, 0 failed, 1 optional live-link test skipped`), and **`pip-audit`** (`No known vulnerabilities found`).

---

## 2. Canonical Baseline Verified (Part A)

| Item | Verified Baseline (`d1fdf8e`) | Phase 6.4 Final |
|---|---:|---:|
| Active temples (`destination_core` / `destination_details`) | `300` / `300` | **`300` / `300`** |
| Inactive historical rows in `yatrasetu_db` | `76` | **`76`** (untouched) |
| Active States / UTs | `32 / 36` | **`32 / 36`** |
| Budget rows (`budget_estimates.csv`) | `9` (`15, 16, 20`) | **`9` (`15, 16, 20`)** |
| Active verified images / pending fallbacks | `283` / `17` | **`283` / `17`** |
| Automated test suite (`yatrasetu_test`) | `189` (`188` pass, `1` skip) | **`191` (`190` pass, `0` fail, `1` skip)** |
| Dependency audit (`pip-audit -r requirements-lock.txt`) | `0` vulnerabilities | **`0` vulnerabilities** |
| Local `yatrasetu_db` `AUTO_INCREMENT` | `999002` | **`999002`** (untouched) |

---

## 3. Before → After Research & Source Metrics (Part B)

| Metric | Phase 6.1 (`d1fdf8e`) | Phase 6.4 Local | Delta |
|---|---:|---:|---:|
| `primary_official_source_url` deep / homepage | `83` / `217` | **`94` / `206`** | `+11` deep |
| `supporting_source_urls` all-homepage-only | `67 / 300` | **`57 / 300`** | `-10` sets |
| `supporting_source_urls` total occurrences | `742` | **`771`** | `+29` (excl. removed `kukke.org`) |
| `supporting_source_urls` `http://` occurrences | `36` | **`36`** | `0` safe same-path HTTPS upgrades found |
| Unique CSV URLs tracked | `629` | **`650`** | `+21` (`0` unchecked) |
| Confidence formula* (`High` / `Medium` / `Low`) | `71` / `171` / `58` | **`73` / `188` / `39`** | **`-19` Low** |
| Description avg / min / max words | `113.69` / `76` / `164` | **`115.23` / `81` / `187`** | `+1.54` avg, `+5` min |
| Descriptions `< 100` words | `19` | **`11`** | **`-8`** |
| Unique `entry_fee_text` (max repeat) | `290 / 300` (`4×`) | **`290 / 300`** (`4×`) | Boilerplate stayed eliminated |

*\*Deterministic structural specificity formula: `High` requires deep primary + ≥1 deep supporting + not in disputed caveat set `{317, 320, 341, 344, 348, 373, 376}`; `Medium` has ≥1 deep URL; `Low` has homepage-only URLs. This is a reproducible source-specificity heuristic, not proof of exhaustive human historical verification.*

---

## 4. Source Verification Ledger Summary (`650` Unique Final URLs)

| Classification | Count | Notes |
|---|---:|---|
| `live` (HTTP `200` or verified Firecrawl scrape) | **`562`** | Includes `27` newly added/verified deep pages & `16` clean canonical redirects |
| `timeout` | **`38`** | Primarily rate-limited/slow Indian `.gov.in` endpoints (not `404/410`) |
| `tls_failure` | **`27`** | Certificate/chain mismatches on `.gov.in` / temple portals |
| `dns_failure` | **`14`** | Local DNS failures (note: `manipurtourism.gov.in/swadesh-darshan-assets/` verified `200 OK` via Firecrawl) |
| `access_restricted_401_403` | **`6`** | WAF/bot-gated portals (`maavaishnodevi.org`, `sabarimalaonline.org`, `taratarini.nic.in/tt/festi.htm`, `sciencedirect.com`, `shriramtirath.com`, `timesofindia.indiatimes.com`) |
| `http_405` | **`1`** | `srjbtkshetra.org` (HEAD/GET method restriction) |
| `connection_refused` | **`1`** | `tourism.py.gov.in` |
| `redirected` | **`1`** | `https://www.gujarattourism.com/` → `:443` (kept clean without `:443`) |
| `404` / `410` permanent dead | **`0`** | Zero confirmed dead links remain |
| `unchecked` | **`0`** | Complete coverage across all `650` unique URLs |

### Security & Upstream-Data Incidents Caught
1. **Removed hijacked domain (`ID 243`, Kukke Subramanya):** `https://kukke.org/` redirected to unrelated domain `https://jeniuscloud.id/`. Removed from `destination_details.csv`; official `itms.kar.nic.in` HRCE links, `karnatakatourism.org/en/`, `dk.nic.in`, and Wikipedia retained.
2. **Rejected upstream government page (`ID 329`, Parasurameswar Temple, Odisha):** `https://odishatourism.gov.in/en/places/parasurameswar-temple` renders content describing *Ananta Basudeba Temple* (13th c., Queen Chandrika Devi) rather than 7th-century Parasurameswar. Excluded.
3. **Why `36` `http://` supporting occurrences remain:** Probing all `32` unique `http://` URLs yielded `0` clean `200 OK` same-path HTTPS equivalents (`10` legacy `asi.nic.in/*.asp` redirect to the ASI homepage, `4` return `404` on HTTPS, and the rest time out/TLS-fail/502). They are preserved honestly pending updated government deep URLs.

---

## 5. Canonical Redirects & Deep Official Link Promotions

**16 clean canonical redirects applied** (with supporting-URL deduplication):
`incredibleindia.gov.in` / `www.incredibleindia.gov.in` → `/en`; `srirangjimandir.org` → `www.`; `www.durgianamandir.in` → apex; `maabhadrakalishaktipeeth.com` → `www.`; `asijodhpurcircle.in` → `www.`; `www.chhattisgarhtourism.in` → `tourism.cgstate.gov.in`; `nashik.gov.in/tourist-place/trimbakeshwar-temple/` → `/en/...`; `karnatakatourism.org` → `/en/`; `kollurmookambika.org` → `www.`; `adyapeath.org` → `www.`; `hooghly.gov.in` → `hooghly.nic.in`; `odishatourism.gov.in` → `/en`; `www.gujaratindia.gov.in/Home/ambaji-temple` → apex; `shreeshamlajivishnutemple.org` → `www.`; `shrihanumansevasamiti.com` → `www.`.

**Promoted official deep primary URLs (`+11` net):**
- `93` Lalita Devi, Naimisharanya → `https://sitapur.nic.in/tourist-place/lalita-devi-temple/`
- `101` Bhadrakali, Kurukshetra → `https://www.incredibleindia.gov.in/en/haryana/kurukshetra/bhadrakali-temple`
- `197` Dirgheswari, North Guwahati → `https://kamrup.assam.gov.in/tourist-place-detail/279`
- `198` Aswaklanta, North Guwahati → `https://kamrup.assam.gov.in/tourist-place-detail/273`
- `241` Edupayala Vana Durga → `https://medak.telangana.gov.in/tourist-place/edupayala-temple/`
- `299` Nalateswari → `https://birbhum.gov.in/gallery/rampurhat/nalateswari-temple/`
- `313` Ghagar Buri Chandi → `https://paschimbardhaman.gov.in/tourist-place/ghagar-buri-temple/`
- `330` Ananta Vasudeva, Bhubaneswar → `https://www.incredibleindia.gov.in/en/odisha/bhubaneswar/ananta-vasudeva-temple`
- `349` Indradamneshwar (Ashok Dham) → `https://lakhisarai.nic.in/tourist-place/ashok-dham-temple/`
- `371` Mahabhairab, Tezpur → `https://sonitpur.assam.gov.in/tourist-place-detail/273`
- `376` Somnath Mahadev, Dabhel → `https://www.dnhddtourism.in/daman/media-gallery-detail/75` *(media gallery only; no historical prose)*

**Verified deep supporting URLs added (`+15` temples):** `82` (`bihariji.org`), `122, 134` (`asi.nic.in/pdf/CPM_List.pdf`), `206–210` (`manipurtourism.gov.in/swadesh-darshan-assets/`), `256` (Kerala Tourism + Incredible India), `257` (Kerala Tourism), `284` (`thirunallarutemple.org/sanipayarchi/`), `317` (Incredible India), `320` (Telegraph India), `341` (`jhardharohar.com` secondary), `350` (Incredible India + `somnath.org/pilgrim-facilities`), `366` (Incredible India), `371` (Incredible India), `373` (`architexturez.net`).

---

## 6. Disputed Factual Records Audit (Part C — 7 Open Records)

*(Note: `ID 310` remains closed from Phase 6.1 physical WBHC plaque verification of 1884.)*

| ID | Temple | Phase 6.4 Findings & Status |
|---:|---|---|
| `317` | Ichhai Ghosher Deul | **Conflicting government dates documented:** Incredible India cites 5th-c. Gupta / 7th–11th or 16th–18th c., whereas `paschimbardhaman.gov.in` cites Binoy Ghosh's 16th–17th c. Both ranges and unconfirmed dedication retained; category remains `Historic Temple`. |
| `320` | Nilamadhab Temple, Bamira | Telegraph India confirms east-facing terracotta *Navaratna* with triple-arch entrances under WBHC protection; local naming divergence (Nilamadhab vs Shiva Linga) remains unresolved. |
| `341` | Tanginath Dham | Peer-reviewed metallurgy (`insa.nic.in` 2011 PDF; Agasti 2023) kept central; secondary `jhardharohar.com` added; categorical `"rust-proof"` claim avoided. |
| `344` | Amreshwar Dham | Official Khunti district confirms significance; independent archival corroboration of the cited 1978 founding date remains unavailable. |
| `348` | Baba Koteshwarnath | Official `gaya.nic.in` notices confirm state-supported observances; 1,008-lingam / 1,700-yr Peepal / 8th-c. or Dwapara Yuga claims remain uncorroborated epigraphically. |
| `373` | Gupteswar Devalaya | Updated with Directorate of Archaeology Director Deepi Rekha Kouli and team (Nabajit Deori, Chabina Hassan, Simran Sambhi, Priyanka Patir), iron clamps, and brick/potsherd samples sent for radiocarbon and OSL dating (results pending). |
| `376` | Somnath Mahadev, Dabhel | Official DNHDD Tourism page (`media-gallery-detail/75`) provides photographs only — no historical text confirming Gangagiri penance or 1972–73 reconstruction; oral-tradition caveat preserved. |

---

## 7. Image Quality Audit & Five-Bucket Reconciliation (Part D)

### Five Mutually Exclusive Status Buckets (`213 + 51 + 15 + 4 + 17 = 300`)

| Status Bucket | Count | IDs / Notes |
|---|---:|---|
| **Approved (verified active)** | **`213`** | Includes `121, 175, 221` visually approved from Phase 6.1 optional review queue |
| **Replaced / Upgraded / Newly Acquired (Phases 5–6.4)** | **`51`** | `44` from Phases 5–6.1 + **`7` new Phase 6.4 upgrades** (`20, 82, 91, 196, 202, 300, 371`) |
| **Retained with Documented Resolution Limitation** | **`15`** | `93, 95, 106, 139 (384×429), 143, 204, 225, 230, 234, 294, 299, 333, 365 (770×578), 372, 373` |
| **Retained — Human Visual Review Recommended** | **`4`** | `88` (dark interior), `111` (archival B&W), `116` (backlit pillars), `184` (idol close-up; Mahurgad fort parapet candidate rejected) |
| **Missing / Pending (Honest Fallback)** | **`17`** | `161, 188, 189, 190, 203, 205, 207, 209, 210, 286, 289, 341, 348, 363, 367, 374, 376` |
| **TOTAL (`image_metadata.json` = `variants.json` = `283`)** | **`300`** | `0` empty `license_url`, `0` NC/ND, `0` missing WebP variants |

### Phase 6.4 Replaced & Upgraded Active Images (`7`)

| ID | Temple | Change | Prev → New Res | Licence & Photographer | New Commons Source |
|---:|---|---|---|---|---|
| `82` | Banke Bihari Temple | **WRONG-TEMPLE FIX** (old lintel read `ठाकुर श्री राधास्नेहबिहारी`) | `1280×1194` → `1280×960` | `CC BY-SA 4.0` • Guptaele | `File:Banke_bihari_(10).JPG` |
| `91` | Bateshwar Temple Complex, Agra | **EXTERIOR UPGRADE** (old showed interior idols & donation text) | `1280×720` → `988×1280` | `CC BY-SA 4.0` • SUDHIR UPADHYAY JI | `File:BATESHWAR_TEMPLE.jpg` |
| `20` | Kashi Vishwanath Temple | **RESOLUTION UPGRADE** (Ganga Dwar framing golden spire) | `621×452` → `1280×881` | `CC BY-SA 4.0` • Ashvin Kaitabhya, clicked by Abhishek Pandey | `File:Ganga_Dwar,_Gateway_of_Corridor_of_Kashi_Vishwanath_Temple,_Varanasi_2.webp` |
| `196` | Umananda Temple | **RESOLUTION UPGRADE** (aerial Peacock Island) | `851×422` → `960×1280` | `CC0` • Newhunterr | `File:Umannda_Temple.jpg` |
| `202` | Malinithan Temple Complex | **RESOLUTION UPGRADE** (carved terracotta entrance) | `681×420` → `1280×834` | `CC BY-SA 4.0` • Nayan j Nath | `File:Entrance_of_Malinithan.jpg` |
| `300` | Kiriteswari Temple | **RESOLUTION UPGRADE** (main red-arched exterior) | `1280×543` → `1280×848` | `CC BY-SA 4.0` • Rangan Datta Wiki | `File:Kiriteshwari_3.jpg` |
| `371` | Mahabhairab Temple | **RESOLUTION UPGRADE** (daylight exterior) | `720×540` → `1280×720` | `CC BY-SA 4.0` • BhuyanBhaskar | `File:Mahabhairav_Temple,_Tezpur_(Assam).jpg` |

**Licence distribution (`283` active):** `CC BY-SA 4.0`: `136`, `CC BY-SA 3.0`: `70`, `CC0`: `18`, `CC BY 4.0`: `16`, `Public domain`: `14`, `CC BY 2.0`: `11`, `CC BY 3.0`: `10`, `CC BY-SA 2.0`: `5`, `GODL-India`: `1`, `CC BY-SA 2.5`: `1`, `CC BY 2.5`: `1`.
**Explicitly NOT substituted:** `ID 363` (Salasar Balaji) remains **pending** — statue-only `File:Salasar,_rajisthan.jpg` was not substituted. `ID 184` (Renuka Devi Mahur) kept its verified idol photo rather than substituting an unconfirmed fort parapet (`File:Mahurgad_Temple.JPG`). `ID 333` (Biraja Devi) kept its `800×532` front spire instead of a wall-blocked back view.

---

## 8. Short Descriptions & Dated Visitor-Policy Updates (Part E)

- **All 10 `destination_details.csv` columns** verified `0` empty values across all `300` rows.
- **8 short descriptions enriched strictly with verified facts:** `84` (Rangji trust institutions + Nov 1, 2026 Dhwaja Stambha renovation), `93` (Sitapur NIC cantilever/elephants), `101` (Incredible India listing), `122` (ASI CPM List Sl. No. 11), `134` (ASI CPM List Sarnath Circle Sl. No. 9), `197` (Kamrup NIC north-bank access & 11th–12th c. carvings), `208` & `209` (Manipur Tourism Swadesh Darshan II Spiritual Circuit).
- **11 descriptions remain `< 100` words** (honestly not padded with unverified prose): `[97, 111, 112, 115, 116, 117, 128, 138, 140, 189, 190]`.
- **Dated `2026-12-29` visitor policies updated:** `82` (Winter 2026–27 `bihariji.org` timings: `8:45 AM–1:00 PM`, `4:30 PM–8:30 PM`), `84` (Nov 1, 2026 *Balalayam* renovation notice), `93` (open all week), `257` (dress code, Virtual Q, helpline `04872556335`), `284` (Sanipeyarchi cycle began Mar 6, 2026), `313` (Tue/Sat & Jan 15 fair), `350` (official Somnath Trust guest-house tariffs excl. GST).

---

## 9. Budget Estimates & Deferred States/UTs (Part F)

- **`budget_estimates.csv` kept strictly at `9` rows (`15, 16, 20` × `{New Delhi, Kolkata, Bengaluru}`).** Verified official Somnath Trust room/dormitory tariffs (`₹90` Non-AC / `₹200` AC dorm; `₹750–₹950` Lilavati/Maheshwari; `₹3,400–₹5,000` Sagar Darshan, excl. GST) were recorded in `ID 350`'s `entry_fee_text` rather than fabricating unverified Indian Railways fares across 3 origin hubs.
- **`4` deferred States/UTs (`32 / 36` represented):** `Mizoram`, `Ladakh`, `Chandigarh`, `Lakshadweep`. Recommendation: **keep `32 / 36` honestly** — Chandi Mandir is in Haryana (not Chandigarh UT), Hemis/Alchi are Buddhist gompas, Mizoram lacks standalone historic temple scope, and Lakshadweep's historic monuments are mosques/excavated Buddhist remains (see [TEMPLE_EXCLUSIONS.md](TEMPLE_EXCLUSIONS.md)).

---

## 10. Application, SEO & Headless Chrome Responsive QA (Part G)

### Code & Template Fixes Applied
- `templates/landing.html`: Replaced stale `"wildlife parks, and coastal escapes"` copy with `"historic temples, sacred circuits, Jyotirlingas, and architectural marvels"`.
- `templates/base.html`: Added `{% block robots %}{% endblock %}` inside `<head>`.
- Added `{% block robots %}<meta name="robots" content="noindex, nofollow">{% endblock %}` to **26** restricted/auth/admin/trip/error templates (`account/*`, `admin/*`, `auth/*`, `trips/*`, `errors/*`, `destinations/form.html`, `destinations/manage.html`).
- Preserved `templates/public/privacy.html`'s `6` `[OWNER TO CONFIRM]` placeholders (zero fabricated legal claims).

### Headless Chrome CDP Verification (`yatrasetu_test`, `127.0.0.1:5055`)
- **Total checks:** **`59`** across **`7` viewports** (`320×640, 375×812, 414×896, 768×1024, 1024×768, 1280×800, 1440×900`) covering guest landing, catalog-gate redirect (`/destinations` → `/login?next=/destinations`), privacy, terms, 404, login, dashboard, discover, explore search, detail pages (`82`, `20`, `363` fallback), budgets (`15` filled + `350` empty), profile, security, trips, CSRF save/unsave toggle, and logout.
- **Horizontal overflow issues:** **`0 / 59`**
- **Console errors:** **`0`**
- **CSP violations:** **`0`** (strict `script-src 'self'; style-src 'self'` compatible with valid `application/ld+json` structured data on `/discover` and `/destinations/*`)
- **`<meta name="robots">` issues:** **`0 / 59`**
- **Interactive save/unsave CSRF toggle:** **`Saved` → `Save`**
- **Logout redirect:** **`/`**
- **`robots.txt` & `sitemap.xml`:** Gated sitemap exposes strictly `/`, `/privacy`, `/terms`; `robots.txt` disallows `/account`, `/trips`, `/admin`, `/manage`, `/auth/`, `/verify-email`, `/reset-password`.
- **Visual screenshot inspection:** Confirmed updated Ganga Dwar photo on `ID 20`, Banke Bihari sandstone gateway on `ID 82`, honest fallback card on `ID 363`, Indian-grouped `₹11,750` budget bars on `ID 15`, and clean mobile `375px` hero layout. *(Note: `loading="lazy"` off-screen images reported `!complete` before scrolling; all checked files confirmed present and non-empty on disk.)*

---

## 11. Test Isolation, Automated Suite & Security Audits (Parts H & I)

- **Hardened `tests/db_test_guard.py`:** Tightened `_ALLOWED_TEST_DB_RE` to `^yatrasetu_(?:test|ci)(?:_[a-z0-9_]+)?$` and added `validate_test_app_env()` enforcing `APP_ENV=testing`. Verified live rejections against both `APP_ENV=development` and `MYSQL_DATABASE=yatrasetu_db`. Expanded `tests/test_db_test_guard.py` (`9` test methods).
- **CSV validation (`python import_data.py --validate-only`):** Passed (`300 destinations, 300 details, 9 budget estimates`; warning for `297` unbudgeted destinations).
- **Isolated `yatrasetu_test` sync:** `destination_core`: `0` ins / `300` skip / `0` rej; `destination_details`: `0` ins / **`76` updated** / `224` skip / `0` rej; `budget_estimates`: `0` ins / `9` skip / `0` rej.
- **Full automated test suite (`APP_ENV=testing MYSQL_DATABASE=yatrasetu_test`):** **`Ran 191 tests in 28.992s — OK (skipped=1)`** (`190 passed, 0 failed, 1 optional live-link test skipped`).
- **Dependency audit (`pip-audit -r requirements-lock.txt`):** **`No known vulnerabilities found`** (exit code `0`).
- **Rolled-back dry-run against `yatrasetu_db` (NO `--apply`):** `destination_core`: `0` ins / `300` skip / `0` rej; `destination_details`: `0` ins / **`76` updated** / `224` skip / `0` rej; `budget_estimates`: `0` ins / `9` skip / `0` rej (`[OK] Dry-run completed cleanly. All database changes rolled back.`).
- **`yatrasetu_db` post-check integrity proof:** Pre- and post-Phase-6.4 `COUNT(*)`, `CHECKSUM TABLE` across all 10 tables, and `AUTO_INCREMENT = 999002` are **100% identical**.

---

## 12. Production-Readiness Checklist (Owner-Side Dependencies)

| Area | Status | Notes |
|---|---|---|
| Flask/MySQL security, CSRF, CSP, sessions, owner isolation | **Ready** | Verified via `191` tests + `59` Chrome checks |
| Dependency vulnerabilities (`requirements-lock.txt`) | **Ready** | `pip-audit`: `0` known vulnerabilities |
| Test-DB isolation fail-closed guard | **Ready** | Hardened regex + `APP_ENV=testing` enforcement |
| `templates/public/privacy.html` legal details | **Owner action** | Fill 6 `[OWNER TO CONFIRM]` placeholders |
| Google & GitHub OAuth credentials | **Owner action** | Optional; set in production `.env` |
| SMTP email delivery (`REQUIRE_EMAIL_VERIFICATION=1`) | **Owner action** | Required in `APP_ENV=production` |
| Public auth anti-bot (Turnstile/CAPTCHA) | **Recommended** | Consider before large-scale public traffic |
| Sync Phase 6.4 `76` `destination_details` rows to `yatrasetu_db` | **Pending approval** | Requires fresh pre-sync backup + `--apply --update-existing-details` |

---

## 13. Complete List of Modified Files in Phase 6.4 (Local, Uncommitted)

- **Code & tests:** `tests/db_test_guard.py`, `tests/test_db_test_guard.py`
- **Templates:** `templates/base.html`, `templates/landing.html`, plus `26` restricted/auth/admin/trip/error templates (`noindex, nofollow`)
- **Data & images:** `destination_details.csv` (`76` rows), `static/images/destinations/` (`7` upgraded JPEGs + `14` WebP variants), `static/images/destinations/image_metadata.json`, `static/images/destinations/variants.json`
- **Documentation:** `README.md`, `docs/IMAGE_CREDITS.md`, `docs/PHASE6_1_FINAL_RESEARCH_AND_QUALITY_AUDIT.md`, `sql/data_dictionary.md`, `docs/PHASE6_4_COMPREHENSIVE_QUALITY_AND_PRODUCT_READINESS_REPORT.md` *(new)*
- **Untouched pre-existing state:** ` D AUDIT.md` (not staged, restored, or modified)

---

## 14. Remaining Human-Decision Items

1. Review and approve local Phase 6.4 changes before committing/pushing to `newrepo` `v2-complete-redesign`.
2. Approve syncing the `76` updated `destination_details` rows into local `yatrasetu_db` (with a fresh external `mysqldump` backup first).
3. Decide whether `ID 363` (Salasar Balaji) stays pending until a free-licensed exterior photograph emerges on Commons (do **not** use statue-only `File:Salasar,_rajisthan.jpg` without explicit sign-off).
4. Supply real legal/hosting/contact values for the 6 `[OWNER TO CONFIRM]` placeholders in `templates/public/privacy.html` and production OAuth/SMTP credentials in `.env`.
5. Confirm whether to retain `32 / 36` States/UTs permanently for the temple heritage scope.
