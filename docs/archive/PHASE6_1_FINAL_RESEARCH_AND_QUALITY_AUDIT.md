# YatraSetu — Phase 6.1: Final Research, Reconciliation & Quality Audit Report

- **Audit & reconciliation date:** `2026-12-28`
- **Repository:** `Priyanshu-172969/YatraSetu-Project`
- **Branch:** `v2-complete-redesign` (starting commit: `34b494a5e8ac909ddf5d75cadc30d09c74243dc2`; Phase 6.1 commit: `5a5b59a72724217cd16e7051db6f26886bb97c48`, pushed to `newrepo`)
- **Active CSV catalogue:** **300 / 300** temples (`serial_no` `1–300`, unchanged `destination_id`s; `0` added, `0` deleted).
- **Approval & sync state:** **Phase 6.1 committed and pushed** (`5a5b59a72724217cd16e7051db6f26886bb97c48`, followed by docs commit `7ce00c5d0cf860f562060220213b13ba341d46e0` and Phase 6.3 test-isolation commit `d1fdf8ecd7cf43a92df27016a92e299695bc96ff` on `newrepo` `v2-complete-redesign`); **GitHub Actions CI succeeded** (Phase 6.3 run `52508406562`). **Local MySQL (`yatrasetu_db`) was synchronised with Phase 6.1 on December 29, 2026** via `python import_data.py --apply --update-existing-details` (`300` active + `76` inactive `destination_core`, `300` `destination_details`, `9` `budget_estimates`, `3` `users`, `3` `auth_tokens` preserved). Pre-existing unstaged ` D AUDIT.md` left untouched. *(This historical report preserves its `2026-12-28` audit baseline; for subsequent Phase 6.4 local updates — not yet committed or synced to `yatrasetu_db` — see [PHASE6_4_COMPREHENSIVE_QUALITY_AND_PRODUCT_READINESS_REPORT.md](PHASE6_4_COMPREHENSIVE_QUALITY_AND_PRODUCT_READINESS_REPORT.md).)*

---

## 1. Before → After Summary Scorecard (Reconciled)

| Metric | Phase 6 (`34b494a`) | Phase 6.1 Reconciled | Notes |
|---|---:|---:|---|
| Active temples (`core` / `details`) | `300` / `300` | **`300` / `300`** | ID `317` finalized as `Historic Temple` |
| Confidence (deterministic formula)* | High `47` / Med `158` / Low `95` | **High `71` / Med `171` / Low `58`** | Reproducible formula; NOT proof of human historical verification |
| `primary_official_source_url` deep / homepage | `49` / `251` | **`83` / `217`** | `+34` net deep official URLs |
| `supporting_source_urls` all-homepage-only | `95 / 300` | **`67 / 300`** | `-28` homepage-only sets |
| `supporting_source_urls` total / `http://` | `766` / `93` | **`742` / `36`** | `53` dead removed, `4` verified HTTPS upgrades |
| Final unique CSV URLs (`404/410` remaining) | `627` (`28` `404/410`) | **`629` (`0` `404/410`)** | See Section 3 for technical failures (DNS/TLS/timeout/403) |
| Description avg / min / max / `<100`w | `111.91` / `76` / `164` / `36` | **`113.69` / `76` / `164` / `19`** | `17` short + `7` disputed updated |
| Unique `entry_fee_text` (max repeat) | `213 / 300` (`62×`, `17×`) | **`290 / 300`** (max **`4×`**) | Boilerplate eliminated |
| Active verified images + WebP variants | `283 / 300` (`17` pending) | **`283 / 300` (`17` pending)** | `+1` acquired (`310`), `+1` upgraded (`262`), **`-1` demoted (`363` branding)** |
| Active budget rows (destinations) | `9` (`15, 16, 20`) | **`9` (`15, 16, 20`)** | `297` honestly unbudgeted; zero fabricated fares |
| States / UTs represented | `32 / 36` | **`32 / 36`** | `Mizoram, Ladakh, Chandigarh, Lakshadweep` deferred |

---

## 2. Diagnosis & Resolution of All 128 Rejected Local MySQL `destination_details` Records

- **Pre-sync local MySQL baseline (historical snapshot prior to December 29, 2026 sync):** `10` InnoDB tables; `destination_core`: `140` active (`70` Phase 1 + `70` Phase 2) + `76` inactive; `destination_details`: `140`; `budget_estimates`: `9`; `users`: `3`; `auth_tokens`: `3`; `trip_plans`: `0`; `saved_destinations`: `0`.
- **Exact root cause:** `import_data.py` is intentionally **append-only by default** — whenever an existing MySQL row differs on any field from the CSV, it marks the row `Rejected` and rolls back the transaction to prevent silent overwrites. **Zero** schema incompatibilities, **zero** validation errors, and **zero** `VARCHAR` overflows were found across all 300 rows.
- **Exact dry-run breakdown (140 Phase 1–2 rows + 160 Phase 3–4 rows):**
  - `destination_core`: Inserted **`160`**, Skipped **`140`**, Rejected **`0`** *(all 140 active DB core rows match CSV 100%; ID `317` is in Phase 4 so it is part of the 160 inserts)*.
  - `destination_details`: Inserted **`160`**, Skipped **`12`** (`[84, 111, 112, 116, 140, 161, 188, 189, 190, 198, 203, 212]`), Rejected **`128`** (`65` Phase 1 + `63` Phase 2; `0` MySQL-only orphans; **`0` non-empty → empty overwrites**).
  - `budget_estimates`: Inserted **`0`**, Skipped **`9`**, Rejected **`0`**.
- **Field-level change counts across the 128 conflicts:** `{'supporting_source_urls': 98, 'description': 68, 'entry_fee_text': 50, 'primary_official_source_url': 32, 'best_time_to_visit': 4, 'opening_hours_text': 2}`
- **Controlled upsert strategy implemented (`import_data.py`):**
  - Added explicit opt-in flag **`--update-existing-details`** (defaults to `False` so default `--apply`/`--dry-run` keeps strict append-only rollback safety).
  - Updates only changed `destination_details` fields via parameterized `UPDATE`, **refuses any non-empty → empty overwrite**, leaves `destination_core`/`budget_estimates` conflict-protected, and never touches `users`, `trip_plans`, or `saved_destinations`.
- **Reconciled dry-run command result (pre-sync check) & completed sync (December 29, 2026):**
  - `destination_core`: **Inserted `160`, Skipped `140`, Rejected `0`** (`300` active + `76` inactive = `376` total after `--apply`)
  - `destination_details`: **Inserted `160`, Updated `128`, Skipped `12`, Rejected `0`** (`300` total after `--apply`)
  - `budget_estimates`: **Inserted `0`, Skipped `9`, Rejected `0`** (`9` total after `--apply`)
  - Executed on **December 29, 2026** with `python import_data.py --apply --update-existing-details` following a verified full external `mysqldump` backup and temporary restore test; transaction committed cleanly with existing `users` (`3`) and `auth_tokens` (`3`) preserved identically.

### Complete List of All 128 Conflicting (Upgradable) Phase 1–2 `destination_details` IDs

| S.No | ID | Temple | Phase | Changed Fields (MySQL → CSV) |
|---:|---:|---|---|---|
| 1 | 15 | Kedarnath Temple | Phase 1 | description, best_time_to_visit, supporting_source_urls |
| 2 | 16 | Shri Mata Vaishno Devi Shrine | Phase 1 | description, best_time_to_visit, entry_fee_text, supporting_source_urls |
| 3 | 20 | Kashi Vishwanath Temple | Phase 1 | description, best_time_to_visit, supporting_source_urls |
| 4 | 72 | Martand Sun Temple | Phase 1 | description, best_time_to_visit, supporting_source_urls |
| 5 | 81 | Shri Ram Janmabhoomi Mandir | Phase 1 | description, entry_fee_text, opening_hours_text, supporting_source_urls |
| 6 | 82 | Banke Bihari Temple | Phase 1 | description, primary_official_source_url, supporting_source_urls |
| 7 | 83 | Radha Raman Temple | Phase 1 | description |
| 9 | 85 | Dwarkadhish Temple, Mathura | Phase 1 | description, entry_fee_text |
| 10 | 86 | Sankat Mochan Hanuman Temple | Phase 1 | description |
| 11 | 87 | Durga Kund Temple | Phase 1 | description, entry_fee_text |
| 12 | 88 | Vindhyavasini Devi Temple | Phase 1 | description, primary_official_source_url, supporting_source_urls |
| 13 | 89 | Gorakhnath Temple | Phase 1 | description, entry_fee_text, supporting_source_urls |
| 14 | 90 | Dashavatara Temple, Deogarh | Phase 1 | description |
| 15 | 91 | Bateshwar Temple Complex, Agra | Phase 1 | description, entry_fee_text |
| 16 | 92 | Bhitargaon Temple | Phase 1 | description |
| 17 | 93 | Lalita Devi Temple, Naimisharanya | Phase 1 | entry_fee_text |
| 18 | 94 | Swaminarayan Akshardham Temple, Delhi | Phase 1 | description, supporting_source_urls |
| 19 | 95 | Chhatarpur Temple | Phase 1 | description, entry_fee_text, primary_official_source_url, supporting_source_urls |
| 20 | 96 | Yogmaya Temple | Phase 1 | description, entry_fee_text |
| 21 | 97 | Gauri Shankar Temple, Delhi | Phase 1 | entry_fee_text |
| 22 | 98 | Durgiana Temple | Phase 1 | description, entry_fee_text |
| 23 | 99 | Mukteshwar Mahadev Temple, Shahpur Kandi | Phase 1 | description, supporting_source_urls |
| 24 | 100 | Sthaneshwar Mahadev Temple | Phase 1 | description, entry_fee_text, supporting_source_urls |
| 25 | 101 | Bhadrakali Temple, Kurukshetra | Phase 1 | entry_fee_text |
| 26 | 102 | Mansa Devi Temple, Panchkula | Phase 1 | description, supporting_source_urls |
| 27 | 103 | Brahma Temple, Pushkar | Phase 1 | description, primary_official_source_url |
| 28 | 104 | Eklingji Temple | Phase 1 | description, supporting_source_urls |
| 29 | 105 | Jagdish Temple, Udaipur | Phase 1 | description, entry_fee_text |
| 30 | 106 | Shrinathji Temple, Nathdwara | Phase 1 | description, supporting_source_urls |
| 31 | 107 | Dilwara Jain Temples | Phase 1 | description |
| 32 | 108 | Ranakpur Jain Temple | Phase 1 | description, primary_official_source_url, supporting_source_urls |
| 33 | 109 | Karni Mata Temple | Phase 1 | description, primary_official_source_url, supporting_source_urls |
| 34 | 110 | Sachiya Mata Temple, Osian | Phase 1 | description, entry_fee_text |
| 37 | 113 | Harshnath Temple | Phase 1 | description, supporting_source_urls |
| 38 | 114 | Ambika Mata Temple, Jagat | Phase 1 | description |
| 39 | 115 | Menal Mahanaleshwar Temple Complex | Phase 1 | supporting_source_urls |
| 41 | 117 | Neelkanth Mahadev Temple, Alwar | Phase 1 | supporting_source_urls |
| 42 | 118 | Rishabhdev Kesariyaji Temple | Phase 1 | description, entry_fee_text, primary_official_source_url, supporting_source_urls |
| 43 | 119 | Masrur Rock-Cut Temple Complex | Phase 1 | description, supporting_source_urls |
| 44 | 120 | Baijnath Shiva Temple, Kangra | Phase 1 | description, entry_fee_text, primary_official_source_url, supporting_source_urls |
| 45 | 121 | Hidimba Devi Temple | Phase 1 | description, entry_fee_text |
| 46 | 122 | Lakshmi Narayan Temple, Chamba | Phase 1 | supporting_source_urls |
| 47 | 123 | Chaurasi Temple Complex, Bharmour | Phase 1 | description, entry_fee_text, supporting_source_urls |
| 48 | 124 | Jwalamukhi Temple | Phase 1 | description, entry_fee_text, supporting_source_urls |
| 49 | 125 | Bajreshwari Devi Temple, Kangra | Phase 1 | description, entry_fee_text, supporting_source_urls |
| 50 | 126 | Naina Devi Temple, Bilaspur | Phase 1 | description, supporting_source_urls |
| 51 | 127 | Bhimakali Temple, Sarahan | Phase 1 | description |
| 52 | 128 | Triloknath Temple, Lahaul | Phase 1 | entry_fee_text, supporting_source_urls |
| 53 | 129 | Badrinath Temple | Phase 1 | description, primary_official_source_url, supporting_source_urls |
| 54 | 130 | Gangotri Temple | Phase 1 | description, entry_fee_text |
| 55 | 131 | Yamunotri Temple | Phase 1 | description, entry_fee_text |
| 56 | 132 | Tungnath Temple | Phase 1 | description, entry_fee_text, primary_official_source_url, supporting_source_urls |
| 57 | 133 | Jageshwar Dham | Phase 1 | description, supporting_source_urls |
| 58 | 134 | Katarmal Sun Temple | Phase 1 | entry_fee_text, supporting_source_urls |
| 59 | 135 | Vaidyanath Temple, Baijnath | Phase 1 | description, entry_fee_text, supporting_source_urls |
| 60 | 136 | Mahasu Devta Temple, Hanol | Phase 1 | description, supporting_source_urls |
| 61 | 137 | Lakhamandal Temple Complex | Phase 1 | description, entry_fee_text, supporting_source_urls |
| 62 | 138 | Devalgarh Temple Complex | Phase 1 | entry_fee_text |
| 63 | 139 | Neelkanth Mahadev Temple, Rishikesh | Phase 1 | description, entry_fee_text |
| 65 | 141 | Shankaracharya Temple, Srinagar | Phase 1 | description |
| 66 | 142 | Kheer Bhawani Temple | Phase 1 | description, supporting_source_urls |
| 67 | 143 | Raghunath Temple, Jammu | Phase 1 | description, primary_official_source_url, supporting_source_urls |
| 68 | 144 | Amarnath Cave Shrine | Phase 1 | description, supporting_source_urls |
| 69 | 145 | Naranag Shiva Temple Complex | Phase 1 | description, supporting_source_urls |
| 70 | 146 | Pandrethan Shiva Temple | Phase 1 | description |
| 71 | 147 | Bhojeshwar Temple, Bhojpur | Phase 2 | primary_official_source_url, supporting_source_urls |
| 72 | 148 | Chausath Yogini Temple, Mitaoli | Phase 2 | supporting_source_urls |
| 73 | 149 | Bateshwar Temple Group, Morena | Phase 2 | supporting_source_urls |
| 74 | 150 | Teli ka Mandir, Gwalior | Phase 2 | supporting_source_urls |
| 75 | 151 | Sas Bahu Temples, Gwalior | Phase 2 | description, primary_official_source_url, supporting_source_urls |
| 76 | 152 | Chausath Yogini Temple, Bhedaghat | Phase 2 | supporting_source_urls |
| 77 | 153 | Gauri Shankar Temple, Bhedaghat | Phase 2 | supporting_source_urls |
| 78 | 154 | Udayeshwar Temple, Udaipur, Vidisha | Phase 2 | supporting_source_urls |
| 79 | 155 | Maladevi Temple, Gyaraspur | Phase 2 | description, entry_fee_text, supporting_source_urls |
| 80 | 156 | Gadarmal Temple, Badoh | Phase 2 | description, supporting_source_urls |
| 81 | 157 | Dashavatara Temple, Badoh | Phase 2 | description, entry_fee_text, supporting_source_urls |
| 82 | 158 | Neelkanth Temple, Mandu | Phase 2 | supporting_source_urls |
| 83 | 159 | Bhoramdeo Temple, Kawardha | Phase 2 | supporting_source_urls |
| 84 | 160 | Madwa Mahal, Bhoramdeo | Phase 2 | supporting_source_urls |
| 86 | 162 | Lakshman Temple, Sirpur | Phase 2 | supporting_source_urls |
| 87 | 163 | Surang Tila, Sirpur | Phase 2 | supporting_source_urls |
| 88 | 164 | Gandheshwar Temple, Sirpur | Phase 2 | description, supporting_source_urls |
| 89 | 165 | Devrani-Jethani Temple Complex, Tala | Phase 2 | supporting_source_urls |
| 90 | 166 | Rajiv Lochan Temple, Rajim | Phase 2 | primary_official_source_url, supporting_source_urls |
| 91 | 167 | Danteshwari Temple, Dantewada | Phase 2 | primary_official_source_url, supporting_source_urls |
| 92 | 168 | Mahamaya Temple, Ratanpur | Phase 2 | primary_official_source_url, supporting_source_urls |
| 93 | 169 | Trimbakeshwar Temple, Nashik | Phase 2 | primary_official_source_url, supporting_source_urls |
| 94 | 170 | Bhimashankar Temple, Pune | Phase 2 | supporting_source_urls |
| 95 | 171 | Grishneshwar Temple, Verul | Phase 2 | supporting_source_urls |
| 96 | 172 | Aundha Nagnath Temple, Hingoli | Phase 2 | supporting_source_urls |
| 97 | 173 | Parli Vaijnath Temple, Beed | Phase 2 | primary_official_source_url, supporting_source_urls |
| 98 | 174 | Mahalaxmi Ambabai Temple, Kolhapur | Phase 2 | primary_official_source_url, supporting_source_urls |
| 99 | 175 | Tulja Bhavani Temple, Tuljapur | Phase 2 | entry_fee_text, opening_hours_text, primary_official_source_url, supporting_source_urls |
| 100 | 176 | Saptashrungi Devi Temple, Vani | Phase 2 | supporting_source_urls |
| 101 | 177 | Kalaram Temple, Nashik | Phase 2 | entry_fee_text, supporting_source_urls |
| 102 | 178 | Gondeshwar Temple, Sinnar | Phase 2 | supporting_source_urls |
| 103 | 179 | Amruteshwar Temple, Ratanwadi | Phase 2 | supporting_source_urls |
| 104 | 180 | Pataleshwar Cave Temple, Pune | Phase 2 | supporting_source_urls |
| 105 | 181 | Kopeshwar Temple, Khidrapur | Phase 2 | primary_official_source_url, supporting_source_urls |
| 106 | 182 | Ambarnath Shiv Temple, Ambarnath | Phase 2 | supporting_source_urls |
| 107 | 183 | Jyotiba Temple, Wadi Ratnagiri | Phase 2 | primary_official_source_url, supporting_source_urls |
| 108 | 184 | Renuka Devi Temple, Mahur | Phase 2 | supporting_source_urls |
| 109 | 185 | Ekvira Devi Temple, Karla | Phase 2 | supporting_source_urls |
| 110 | 186 | Siddhivinayak Temple, Mumbai | Phase 2 | primary_official_source_url, supporting_source_urls |
| 111 | 187 | Sri Vetrimalai Murugan Temple, Port Blair | Phase 2 | entry_fee_text, supporting_source_urls |
| 115 | 191 | Kamakhya Temple, Guwahati | Phase 2 | primary_official_source_url, supporting_source_urls |
| 116 | 192 | Hayagriva Madhava Temple, Hajo | Phase 2 | entry_fee_text, supporting_source_urls |
| 117 | 193 | Navagraha Temple, Guwahati | Phase 2 | description, entry_fee_text, primary_official_source_url, supporting_source_urls |
| 118 | 194 | Sukreswar Temple, Guwahati | Phase 2 | entry_fee_text, primary_official_source_url, supporting_source_urls |
| 119 | 195 | Ugratara Temple, Guwahati | Phase 2 | entry_fee_text, primary_official_source_url |
| 120 | 196 | Umananda Temple, Peacock Island | Phase 2 | primary_official_source_url, supporting_source_urls |
| 121 | 197 | Dirgheswari Temple, North Guwahati | Phase 2 | entry_fee_text |
| 123 | 199 | Doul Govinda Temple, North Guwahati | Phase 2 | description, entry_fee_text, supporting_source_urls |
| 124 | 200 | Negheriting Shiva Doul, Golaghat | Phase 2 | description, entry_fee_text, supporting_source_urls |
| 125 | 201 | Sivadol Temple Complex, Sivasagar | Phase 2 | primary_official_source_url, supporting_source_urls |
| 126 | 202 | Malinithan Temple Complex, Likabali | Phase 2 | primary_official_source_url, supporting_source_urls |
| 128 | 204 | Nartiang Durga Temple, West Jaintia Hills | Phase 2 | entry_fee_text, supporting_source_urls |
| 129 | 205 | Mahadev Khola Temple, Shillong | Phase 2 | description, entry_fee_text, primary_official_source_url, supporting_source_urls |
| 130 | 206 | Shree Shree Govindajee Temple, Imphal | Phase 2 | supporting_source_urls |
| 131 | 207 | Shri Bijoy Govindajee Temple, Sagolband | Phase 2 | description, entry_fee_text |
| 132 | 208 | Shri Gopinath Temple, Bishnupur | Phase 2 | entry_fee_text |
| 133 | 209 | Shri Bungshibudon Temple, Khangabok | Phase 2 | description |
| 134 | 210 | Kaina Temple, Thoubal | Phase 2 | description, supporting_source_urls |
| 135 | 211 | Kirateshwar Mahadev Temple, Legship | Phase 2 | entry_fee_text, supporting_source_urls |
| 137 | 213 | Tripura Sundari Temple, Matabari | Phase 2 | entry_fee_text, primary_official_source_url, supporting_source_urls |
| 138 | 214 | Chaturdasha Devata Temple, Old Agartala | Phase 2 | entry_fee_text, supporting_source_urls |
| 139 | 215 | Kasba Kali Temple, Kamalasagar | Phase 2 | entry_fee_text, supporting_source_urls |
| 140 | 216 | Bhubaneswari Temple, Udaipur, Tripura | Phase 2 | supporting_source_urls |

*(Full field-by-field before/after JSON diff saved in session scratch `phase6_1/mysql_128_diff.json` for pre-write review.)*

---

## 3. Reconciled Source-Verification Status (629 Unique Final CSV URLs)

- **Baseline check (`627` unique URLs / `1,066` occurrences on `2026-12-28`):** `live: 461`, `redirected: 21`, `404_410: 28`, `dns_failure: 35`, `timeout: 39`, `tls_failure: 27`, `connection_refused: 11`, `access_restricted_401_403: 4`, `http_405: 1`.
- **Final CSV URL breakdown (`629` unique = `552` retained from baseline + `77` newly introduced/changed in Phase 6.1, all `77` rechecked live on `2026-12-28`):**
  - Combined classifications across all **`629`** unique final URLs: **`{'live': 524, 'access_restricted_401_403': 6, 'timeout': 38, 'redirected': 18, 'http_405': 1, 'tls_failure': 27, 'dns_failure': 14, 'connection_refused': 1}`**
  - **`77` newly introduced/changed URLs:** `74` returned HTTP `200 OK` (`live`), `2` returned HTTP `403` bot-gate (`timesofindia.indiatimes.com` Gupteswar article, `sciencedirect.com` Agasti 2023 — **both read directly via Firecrawl scrape**), `1` timed out on `urllib` (`utsav.gov.in/view-darshan/shri-tuljapur-mandir` — **read directly via Firecrawl scrape**). **`0` `404/410` among the 77 new URLs.**
- **Critical honesty caveat:** HTTP `200 OK` proves **technical reachability only**, NOT that a page substantiates every associated claim about a temple, nor that a homepage URL covers temple-specific facts. Likewise, `dns_failure` (`14`), `timeout` (`38`), `tls_failure` (`27`), `access_restricted_401_403` (`6`), `http_405` (`1`), and `connection_refused` (`1`) remain explicitly separated from permanent `404/410` removals (`0` remaining). Several WAF-gated portals (`srjbtkshetra.org`, `maavaishnodevi.org`, `sabarimalaonline.org`, `shriramtirath.com`) were verified live via Firecrawl browser/scrape.

---

## 4. Reconciled Image Register & Active-File Findings (All 300 Destinations)

### Five-Bucket Mutually Exclusive Status Breakdown (`210 + 44 + 20 + 9 + 17 = 300`)

| Status Bucket | Count | Definition |
|---|---:|---|
| **Approved (verified active)** | **`210`** | Clean, permissive licence, `min dim >= 600px`, no unresolved interior/crop/watermark flag |
| **Replaced / Upgraded / Newly Acquired & Verified** | **`44`** | Replaced wrong/watermarked/unsuitable photos, upgraded res, or acquired in Phases 5–6.1 (incl. `310`, `262`) |
| **Retained with Documented Limitations** | **`20`** | Authentic, watermark-free active files retained pending hi-res uploads (`min dim < 600px` + `365` at `770×578`) |
| **Retained — Human Visual Review Recommended** | **`9`** | Authentic active files flagged in Phase 5 optional upgrades as interior/idol/dark/monochrome/obstructed |
| **Missing / Pending (Honest Fallback)** | **`17`** | Zero approved active file on disk (`16` unresolved + **`363` demoted in Phase 6.1**) |
| **TOTAL (`image_metadata.json` active = `283`)** | **`300`** | Strictly synced with `variants.json` and files on disk (`0` mismatches) |

### Explicit Active-File vs Alternative-Candidate Reconciliation for IDs `139`, `363`, `365`

| ID | Temple | **Active File Visually Inspected** | **Alternative Candidates Rejected** | Final Status |
|---:|---|---|---|---|
| `139` | Neelkanth Mahadev Temple, Rishikesh | `139-neelkanth-mahadev-temple-rishikesh.jpg` (`384×429`, `PD-self`) — **AUTHENTIC** (Hindi signboard reads `नीलकण्ठ महादेव मन्दिर`, tiered Garhwali/Dravidian shikhara, **zero watermark**), **low resolution (`384×429`)**. | `File:Neelkanth_mahadev_mandir.jpg` (`1600×1200`) — **alternative candidate rejected** (actually Mughal/Rajasthani arched masonry, wrong temple). | **RETAINED WITH LIMITATION** (`384×429`) |
| `363` | Salasar Balaji Temple | `363-salasar-balaji-temple.jpg` (`1080×1161`, `CC BY-SA 4.0`) — **FAILED:** deity close-up carrying **overlaid `@salasarbalaji` / `SalasarBalajiLiveDarshan` social-media icons & orange emblem branding** along bottom edge. **Removed from disk & registry.** | `File:Salasar_balaji_01.jpg` (**Dreamstime watermark** — rejected); `File:Salasar,_rajisthan.jpg` (clean outdoor statue, not main temple facade — **not substituted**; kept aside pending an explicit owner decision). | **DEMOTED → PENDING** |
| `365` | Mehandipur Balaji Temple | `365-mehandipur-balaji-temple.jpg` (`770×578`, `CC BY-SA 4.0`) — **AUTHENTIC** exterior Rajput/chhatri facade with pilgrims, **zero watermark**, **moderate/low resolution (`770×578`)**. | `Mehandipur_balaji.jpg` & `Mehndipur balaji(hanuman temple).jpg` (letterboxed statues), `Mehandipur-Balaji-Temple.png` (banner w/ yellow text), `Mehandipur Balaji todabhim.jpg` (pink-line scan) — **all alternative candidates rejected**. | **RETAINED WITH LIMITATION** (`770×578`) |

- **Active pending IDs (`17`):** `[161, 188, 189, 190, 203, 205, 207, 209, 210, 286, 289, 341, 348, 363, 367, 374, 376]`
- **Retained with resolution limitation (`20`):** `[20, 93, 95, 106, 139, 143, 196, 202, 204, 225, 230, 234, 294, 299, 300, 333, 365, 371, 372, 373]`
- **Human review optional queue (`9`):** `[82, 88, 91, 111, 116, 121, 175, 184, 221]`

---

## 5. ID `317` (Ichhai Ghosher Deul) Finalized Classification

- **`category`:** **`Historic Temple`** *(added to `ALLOWED_CATEGORIES` in both `import_data.py` and `app.py`; not classified as `Temple Complex` because no evidence establishes multiple shrines)*
- **`temple_tradition`:** **`Shaiva worship, with the local Shakta/Bhagabati tradition documented separately`** (`79` chars; fits `VARCHAR(80)`)
- **Description & uncertainty:** Preserves Binoy Ghosh (16th–17th c.) & David J. McCutchion (20-ft-square brick rekha deul) from `paschimbardhaman.gov.in`, explicitly keeping the original presiding dedication disputed/unconfirmed.

---

## 6. Deterministic Research-Confidence Formula & Reproducible Results

```python
DISPUTED_CAVEAT = {317, 320, 341, 344, 348, 373, 376}
p_deep = not is_homepage(primary_official_source_url)
s_deep = any(not is_homepage(u) for u in split_supporting_urls(supporting_source_urls))
# High:   p_deep and s_deep and destination_id not in DISPUTED_CAVEAT
# Medium: not High and (p_deep or s_deep)
# Low:    not p_deep and not s_deep
```
- **Reproduced final counts:** **High: `71`**, **Medium: `171`**, **Low: `58`** (sum = `300`).
- **Important caveat:** This is a **structural source-specificity heuristic** (deep URL presence + disputed-ID exclusion), **not** an automated claim of human-verified historical truth.

---

## 7. Budget Coverage & Local MySQL Summary

- **Budget coverage:** **`9` rows covering `3 / 300` destinations** (`15, 16, 20` × `{New Delhi, Kolkata, Bengaluru}`), all passing exact 8-component math (`date_checked=2026-10-25`), all marked `Low (prototype; live fares not verified)`. **`297` destinations remain honestly unbudgeted.**
- **Geographical coverage:** **`32 / 36` States/UTs** (`Mizoram, Ladakh, Chandigarh, Lakshadweep` remain deferred — Chandi Mandir is in Haryana; Hemis/Alchi are gompas; Lakshadweep has mosques/excavated Buddhist remains).
- **Local MySQL (synchronised December 29, 2026):** `300` active destinations (`70` P1 + `70` P2 + `70` P3 + `90` P4) + `76` inactive historical records (`376` `destination_core` total), `300` `destination_details`, `9` `budget_estimates`, `3` `users`, `3` `auth_tokens`, `0` `oauth_accounts` / `rate_limits` / `saved_destinations` / `trip_plans` / `trip_plan_destinations`. Applied via `python import_data.py --apply --update-existing-details` (`160` core inserted, `160` details inserted, `128` details updated, `12` skipped, `9` budgets skipped, `0` rejected) after a verified external `mysqldump` backup and restore test.

---

## 8. Completed vs Unresolved vs Approval-Required

- **Completed in this reconciliation:** All `128` detail rejections diagnosed & reconciled with `--update-existing-details` dry-run (`0` rejected, `0` empty overwrites, `0` VARCHAR overflows); ID `363` active watermarked image demoted & removed (remains **pending**); active files `139` (`384×429`, low resolution) & `365` (`770×578`, moderate/low resolution) visually inspected, retained with documented resolution limitations, and separated from rejected alternatives; ID `317` finalized (`Historic Temple`); all `77` new URLs rechecked (`0` `404/410`); confidence formula documented & reproduced (`71/171/58`); image register reconciled (`283 / 300`). Phase 6.1 code/data/image changes are committed and pushed as `5a5b59a72724217cd16e7051db6f26886bb97c48` on `newrepo` `v2-complete-redesign` (GitHub Actions CI run succeeded).
- **Unresolved (documented honestly, no fabrication):** `17` pending images (incl. `363`, which remains pending — do not substitute the statue-only `File:Salasar,_rajisthan.jpg` without an explicit owner decision), `20` resolution-limited retained photos (incl. `139` at `384×429` and `365` at `770×578`), `9` optional human-review images, `217` homepage-only primary URLs, `67` homepage-only supporting sets, `36` HTTP supporting URLs, technical non-live `.gov.in` endpoints (`DNS/TLS/timeout/403/405/refused`), `297` unbudgeted destinations, `4` deferred States/UTs, and open scholarly caveats (`317, 320, 341, 344, 348, 373, 376`).
- **Approval-required / follow-up items:** Phase 6.1 local MySQL synchronisation and Phase 6.3 test-isolation commit (`d1fdf8ecd7cf43a92df27016a92e299695bc96ff`, CI run `52508406562`) are **complete**. Subsequent Phase 6.4 local updates (image fixes, `76` `destination_details` improvements, `noindex` meta tags, and Chrome QA) are documented in [PHASE6_4_COMPREHENSIVE_QUALITY_AND_PRODUCT_READINESS_REPORT.md](PHASE6_4_COMPREHENSIVE_QUALITY_AND_PRODUCT_READINESS_REPORT.md) and remain pending review before commit or syncing `yatrasetu_db`. *(Note: `destination_core.AUTO_INCREMENT` remains `999002` — harmless gap; no reset scheduled.)*

---

## 9. Destination-Wise Exception Register (Non-Budget Exceptions)

*(All `297` destinations except `15, 16, 20` also lack budget estimates.)*

| S.No | ID | Temple | State / UT | Exception Flags |
|---:|---:|---|---|---|
| 2 | 16 | Shri Mata Vaishno Devi Shrine | Jammu and Kashmir | PRIMARY_HOMEPAGE, PRIMARY_ACCESS_RESTRICTED_401_403 |
| 3 | 20 | Kashi Vishwanath Temple | Uttar Pradesh | IMG_LIMITED(621x452) |
| 4 | 72 | Martand Sun Temple | Jammu and Kashmir | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 5 | 81 | Shri Ram Janmabhoomi Mandir | Uttar Pradesh | PRIMARY_HOMEPAGE, PRIMARY_HTTP_405 |
| 6 | 82 | Banke Bihari Temple | Uttar Pradesh | IMG_HUMAN_REVIEW |
| 7 | 83 | Radha Raman Temple | Uttar Pradesh | PRIMARY_HOMEPAGE |
| 8 | 84 | Rangji Temple | Uttar Pradesh | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE, DESC_SHORT(76w) |
| 9 | 85 | Dwarkadhish Temple, Mathura | Uttar Pradesh | PRIMARY_HOMEPAGE |
| 10 | 86 | Sankat Mochan Hanuman Temple | Uttar Pradesh | PRIMARY_HOMEPAGE |
| 11 | 87 | Durga Kund Temple | Uttar Pradesh | PRIMARY_HOMEPAGE |
| 12 | 88 | Vindhyavasini Devi Temple | Uttar Pradesh | IMG_HUMAN_REVIEW |
| 13 | 89 | Gorakhnath Temple | Uttar Pradesh | PRIMARY_HOMEPAGE |
| 14 | 90 | Dashavatara Temple, Deogarh | Uttar Pradesh | PRIMARY_HOMEPAGE |
| 15 | 91 | Bateshwar Temple Complex, Agra | Uttar Pradesh | IMG_HUMAN_REVIEW, PRIMARY_HOMEPAGE |
| 16 | 92 | Bhitargaon Temple | Uttar Pradesh | PRIMARY_HOMEPAGE |
| 17 | 93 | Lalita Devi Temple, Naimisharanya | Uttar Pradesh | IMG_LIMITED(550x413), PRIMARY_HOMEPAGE, DESC_SHORT(87w) |
| 18 | 94 | Swaminarayan Akshardham Temple, Delhi | Delhi | PRIMARY_HOMEPAGE |
| 19 | 95 | Chhatarpur Temple | Delhi | IMG_LIMITED(800x555), PRIMARY_HOMEPAGE |
| 20 | 96 | Yogmaya Temple | Delhi | PRIMARY_HOMEPAGE |
| 21 | 97 | Gauri Shankar Temple, Delhi | Delhi | PRIMARY_HOMEPAGE, DESC_SHORT(94w) |
| 22 | 98 | Durgiana Temple | Punjab | PRIMARY_HOMEPAGE |
| 24 | 100 | Sthaneshwar Mahadev Temple | Haryana | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 25 | 101 | Bhadrakali Temple, Kurukshetra | Haryana | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE, DESC_SHORT(89w) |
| 26 | 102 | Mansa Devi Temple, Panchkula | Haryana | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 28 | 104 | Eklingji Temple | Rajasthan | PRIMARY_HOMEPAGE |
| 29 | 105 | Jagdish Temple, Udaipur | Rajasthan | PRIMARY_HOMEPAGE |
| 30 | 106 | Shrinathji Temple, Nathdwara | Rajasthan | IMG_LIMITED(275x189), PRIMARY_HOMEPAGE |
| 31 | 107 | Dilwara Jain Temples | Rajasthan | PRIMARY_HOMEPAGE |
| 32 | 108 | Ranakpur Jain Temple | Rajasthan | SUPP_HTTP |
| 34 | 110 | Sachiya Mata Temple, Osian | Rajasthan | PRIMARY_HOMEPAGE |
| 35 | 111 | Sun Temple, Osian | Rajasthan | IMG_HUMAN_REVIEW, PRIMARY_HOMEPAGE, DESC_SHORT(86w) |
| 36 | 112 | Kiradu Temple Complex | Rajasthan | PRIMARY_HOMEPAGE, DESC_SHORT(90w) |
| 37 | 113 | Harshnath Temple | Rajasthan | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 38 | 114 | Ambika Mata Temple, Jagat | Rajasthan | PRIMARY_HOMEPAGE |
| 39 | 115 | Menal Mahanaleshwar Temple Complex | Rajasthan | PRIMARY_HOMEPAGE, DESC_SHORT(81w) |
| 40 | 116 | Ramgarh Bhand Deora Temple | Rajasthan | IMG_HUMAN_REVIEW, PRIMARY_HOMEPAGE, DESC_SHORT(92w) |
| 41 | 117 | Neelkanth Mahadev Temple, Alwar | Rajasthan | PRIMARY_HOMEPAGE, PRIMARY_TLS_FAILURE, DESC_SHORT(86w) |
| 43 | 119 | Masrur Rock-Cut Temple Complex | Himachal Pradesh | PRIMARY_HOMEPAGE |
| 45 | 121 | Hidimba Devi Temple | Himachal Pradesh | IMG_HUMAN_REVIEW, PRIMARY_HOMEPAGE |
| 46 | 122 | Lakshmi Narayan Temple, Chamba | Himachal Pradesh | PRIMARY_HOMEPAGE, DESC_SHORT(91w) |
| 47 | 123 | Chaurasi Temple Complex, Bharmour | Himachal Pradesh | PRIMARY_HOMEPAGE |
| 48 | 124 | Jwalamukhi Temple | Himachal Pradesh | PRIMARY_HOMEPAGE |
| 49 | 125 | Bajreshwari Devi Temple, Kangra | Himachal Pradesh | PRIMARY_HOMEPAGE |
| 50 | 126 | Naina Devi Temple, Bilaspur | Himachal Pradesh | PRIMARY_HOMEPAGE |
| 51 | 127 | Bhimakali Temple, Sarahan | Himachal Pradesh | PRIMARY_HOMEPAGE |
| 52 | 128 | Triloknath Temple, Lahaul | Himachal Pradesh | PRIMARY_HOMEPAGE, DESC_SHORT(96w) |
| 54 | 130 | Gangotri Temple | Uttarakhand | PRIMARY_HOMEPAGE |
| 55 | 131 | Yamunotri Temple | Uttarakhand | PRIMARY_HOMEPAGE |
| 56 | 132 | Tungnath Temple | Uttarakhand | SUPP_HTTP |
| 57 | 133 | Jageshwar Dham | Uttarakhand | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 58 | 134 | Katarmal Sun Temple | Uttarakhand | PRIMARY_HOMEPAGE, DESC_SHORT(94w) |
| 59 | 135 | Vaidyanath Temple, Baijnath | Uttarakhand | PRIMARY_HOMEPAGE |
| 60 | 136 | Mahasu Devta Temple, Hanol | Uttarakhand | PRIMARY_HOMEPAGE |
| 61 | 137 | Lakhamandal Temple Complex | Uttarakhand | PRIMARY_HOMEPAGE |
| 62 | 138 | Devalgarh Temple Complex | Uttarakhand | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE, DESC_SHORT(92w) |
| 63 | 139 | Neelkanth Mahadev Temple, Rishikesh | Uttarakhand | IMG_LIMITED(384x429), PRIMARY_HOMEPAGE |
| 64 | 140 | Avantishwar Temple, Avantipora | Jammu and Kashmir | PRIMARY_HOMEPAGE, DESC_SHORT(93w) |
| 65 | 141 | Shankaracharya Temple, Srinagar | Jammu and Kashmir | PRIMARY_HOMEPAGE, PRIMARY_DNS_FAILURE |
| 66 | 142 | Kheer Bhawani Temple | Jammu and Kashmir | PRIMARY_HOMEPAGE, PRIMARY_DNS_FAILURE |
| 67 | 143 | Raghunath Temple, Jammu | Jammu and Kashmir | IMG_LIMITED(518x740) |
| 68 | 144 | Amarnath Cave Shrine | Jammu and Kashmir | PRIMARY_HOMEPAGE |
| 69 | 145 | Naranag Shiva Temple Complex | Jammu and Kashmir | PRIMARY_HOMEPAGE |
| 70 | 146 | Pandrethan Shiva Temple | Jammu and Kashmir | PRIMARY_HOMEPAGE |
| 71 | 147 | Bhojeshwar Temple, Bhojpur | Madhya Pradesh | SUPP_HTTP |
| 72 | 148 | Chausath Yogini Temple, Mitaoli | Madhya Pradesh | PRIMARY_HOMEPAGE |
| 73 | 149 | Bateshwar Temple Group, Morena | Madhya Pradesh | PRIMARY_HOMEPAGE |
| 74 | 150 | Teli ka Mandir, Gwalior | Madhya Pradesh | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 76 | 152 | Chausath Yogini Temple, Bhedaghat | Madhya Pradesh | PRIMARY_HOMEPAGE |
| 77 | 153 | Gauri Shankar Temple, Bhedaghat | Madhya Pradesh | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 78 | 154 | Udayeshwar Temple, Udaipur, Vidisha | Madhya Pradesh | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 79 | 155 | Maladevi Temple, Gyaraspur | Madhya Pradesh | PRIMARY_HOMEPAGE |
| 80 | 156 | Gadarmal Temple, Badoh | Madhya Pradesh | PRIMARY_HOMEPAGE |
| 81 | 157 | Dashavatara Temple, Badoh | Madhya Pradesh | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 82 | 158 | Neelkanth Temple, Mandu | Madhya Pradesh | PRIMARY_HOMEPAGE |
| 83 | 159 | Bhoramdeo Temple, Kawardha | Chhattisgarh | PRIMARY_HOMEPAGE |
| 84 | 160 | Madwa Mahal, Bhoramdeo | Chhattisgarh | PRIMARY_HOMEPAGE |
| 85 | 161 | Chherki Mahal, Bhoramdeo | Chhattisgarh | IMG_PENDING, PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 86 | 162 | Lakshman Temple, Sirpur | Chhattisgarh | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 87 | 163 | Surang Tila, Sirpur | Chhattisgarh | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 88 | 164 | Gandheshwar Temple, Sirpur | Chhattisgarh | PRIMARY_HOMEPAGE |
| 89 | 165 | Devrani-Jethani Temple Complex, Tala | Chhattisgarh | PRIMARY_HOMEPAGE |
| 91 | 167 | Danteshwari Temple, Dantewada | Chhattisgarh | SUPP_HTTP |
| 94 | 170 | Bhimashankar Temple, Pune | Maharashtra | PRIMARY_HOMEPAGE |
| 95 | 171 | Grishneshwar Temple, Verul | Maharashtra | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 96 | 172 | Aundha Nagnath Temple, Hingoli | Maharashtra | PRIMARY_HOMEPAGE |
| 98 | 174 | Mahalaxmi Ambabai Temple, Kolhapur | Maharashtra | SUPP_ALL_HOMEPAGE |
| 99 | 175 | Tulja Bhavani Temple, Tuljapur | Maharashtra | IMG_HUMAN_REVIEW, PRIMARY_HOMEPAGE |
| 100 | 176 | Saptashrungi Devi Temple, Vani | Maharashtra | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 101 | 177 | Kalaram Temple, Nashik | Maharashtra | PRIMARY_HOMEPAGE |
| 102 | 178 | Gondeshwar Temple, Sinnar | Maharashtra | PRIMARY_HOMEPAGE |
| 103 | 179 | Amruteshwar Temple, Ratanwadi | Maharashtra | PRIMARY_HOMEPAGE |
| 104 | 180 | Pataleshwar Cave Temple, Pune | Maharashtra | PRIMARY_HOMEPAGE |
| 106 | 182 | Ambarnath Shiv Temple, Ambarnath | Maharashtra | PRIMARY_HOMEPAGE |
| 108 | 184 | Renuka Devi Temple, Mahur | Maharashtra | IMG_HUMAN_REVIEW, PRIMARY_HOMEPAGE |
| 109 | 185 | Ekvira Devi Temple, Karla | Maharashtra | PRIMARY_HOMEPAGE |
| 110 | 186 | Siddhivinayak Temple, Mumbai | Maharashtra | PRIMARY_HOMEPAGE |
| 111 | 187 | Sri Vetrimalai Murugan Temple, Port Blair | Andaman and Nicobar Islands | PRIMARY_HOMEPAGE, PRIMARY_TIMEOUT |
| 112 | 188 | Naval Kali Temple, Port Blair | Andaman and Nicobar Islands | IMG_PENDING, PRIMARY_HOMEPAGE, PRIMARY_TIMEOUT, SUPP_ALL_HOMEPAGE |
| 113 | 189 | Sri Lakshmi Narayan Temple, Port Blair | Andaman and Nicobar Islands | IMG_PENDING, PRIMARY_HOMEPAGE, PRIMARY_TIMEOUT, SUPP_ALL_HOMEPAGE, DESC_SHORT(91w) |
| 114 | 190 | Radha Krishna Temple, Port Blair | Andaman and Nicobar Islands | IMG_PENDING, PRIMARY_HOMEPAGE, PRIMARY_TIMEOUT, SUPP_ALL_HOMEPAGE, DESC_SHORT(97w) |
| 116 | 192 | Hayagriva Madhava Temple, Hajo | Assam | PRIMARY_HOMEPAGE |
| 119 | 195 | Ugratara Temple, Guwahati | Assam | SUPP_ALL_HOMEPAGE |
| 120 | 196 | Umananda Temple, Peacock Island | Assam | IMG_LIMITED(851x422) |
| 121 | 197 | Dirgheswari Temple, North Guwahati | Assam | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE, DESC_SHORT(93w) |
| 122 | 198 | Aswaklanta Temple, North Guwahati | Assam | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 123 | 199 | Doul Govinda Temple, North Guwahati | Assam | PRIMARY_HOMEPAGE |
| 124 | 200 | Negheriting Shiva Doul, Golaghat | Assam | PRIMARY_HOMEPAGE |
| 125 | 201 | Sivadol Temple Complex, Sivasagar | Assam | SUPP_ALL_HOMEPAGE |
| 126 | 202 | Malinithan Temple Complex, Likabali | Arunachal Pradesh | IMG_LIMITED(681x420), PRIMARY_HOMEPAGE, SUPP_HTTP |
| 127 | 203 | Akashiganga Temple, Lower Siang | Arunachal Pradesh | IMG_PENDING, PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 128 | 204 | Nartiang Durga Temple, West Jaintia Hills | Meghalaya | IMG_LIMITED(720x453), PRIMARY_HOMEPAGE |
| 129 | 205 | Mahadev Khola Temple, Shillong | Meghalaya | IMG_PENDING, PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 130 | 206 | Shree Shree Govindajee Temple, Imphal | Manipur | PRIMARY_HOMEPAGE |
| 131 | 207 | Shri Bijoy Govindajee Temple, Sagolband | Manipur | IMG_PENDING, PRIMARY_HOMEPAGE, PRIMARY_DNS_FAILURE, SUPP_ALL_HOMEPAGE |
| 132 | 208 | Shri Gopinath Temple, Bishnupur | Manipur | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE, DESC_SHORT(89w) |
| 133 | 209 | Shri Bungshibudon Temple, Khangabok | Manipur | IMG_PENDING, PRIMARY_HOMEPAGE, PRIMARY_DNS_FAILURE, SUPP_ALL_HOMEPAGE, DESC_SHORT(98w) |
| 134 | 210 | Kaina Temple, Thoubal | Manipur | IMG_PENDING, PRIMARY_HOMEPAGE, PRIMARY_DNS_FAILURE |
| 135 | 211 | Kirateshwar Mahadev Temple, Legship | Sikkim | PRIMARY_HOMEPAGE |
| 136 | 212 | Siddhesvara Dham (Solophok Char Dham), Namchi | Sikkim | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 138 | 214 | Chaturdasha Devata Temple, Old Agartala | Tripura | PRIMARY_HOMEPAGE |
| 139 | 215 | Kasba Kali Temple, Kamalasagar | Tripura | PRIMARY_HOMEPAGE |
| 140 | 216 | Bhubaneswari Temple, Udaipur, Tripura | Tripura | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 141 | 217 | Sri Kalahasteeswara Temple, Srikalahasti | Andhra Pradesh | PRIMARY_HOMEPAGE |
| 142 | 218 | Kanaka Durga Temple, Vijayawada | Andhra Pradesh | PRIMARY_HOMEPAGE |
| 143 | 219 | Simhachalam Varaha Lakshmi Narasimha Swamy Temple | Andhra Pradesh | PRIMARY_HOMEPAGE |
| 145 | 221 | Mahanandiswara Swamy Temple, Mahanandi | Andhra Pradesh | IMG_HUMAN_REVIEW, PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 146 | 222 | Yaganti Uma Maheswara Temple | Andhra Pradesh | PRIMARY_HOMEPAGE |
| 148 | 224 | Draksharamam Bhimeswara Swamy Temple | Andhra Pradesh | PRIMARY_HOMEPAGE |
| 149 | 225 | Antarvedi Lakshmi Narasimha Swamy Temple | Andhra Pradesh | IMG_LIMITED(662x485), PRIMARY_TLS_FAILURE |
| 150 | 226 | Sri Golingeswara Swamy Temple, Biccavolu | Andhra Pradesh | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 151 | 227 | Pushpagiri Temple Complex | Andhra Pradesh | PRIMARY_HOMEPAGE, PRIMARY_TLS_FAILURE, SUPP_HTTP |
| 152 | 228 | Sri Kurmanathaswamy Temple, Srikurmam | Andhra Pradesh | PRIMARY_HOMEPAGE, PRIMARY_TLS_FAILURE |
| 153 | 229 | Sri Puruhutika Devi Temple, Pithapuram | Andhra Pradesh | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 154 | 230 | Thousand Pillar Temple, Hanamkonda | Telangana | IMG_LIMITED(1280x508) |
| 155 | 231 | Bhadrakali Temple, Warangal | Telangana | PRIMARY_HOMEPAGE, PRIMARY_TLS_FAILURE |
| 156 | 232 | Jogulamba Temple, Alampur | Telangana | PRIMARY_HOMEPAGE |
| 158 | 234 | Chilkur Balaji Temple | Telangana | IMG_LIMITED(640x480), PRIMARY_HOMEPAGE, PRIMARY_TLS_FAILURE |
| 159 | 235 | Kondagattu Anjaneya Swamy Temple | Telangana | PRIMARY_HOMEPAGE |
| 160 | 236 | Gnana Saraswati Temple, Basar | Telangana | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 161 | 237 | Sri Raja Rajeshwara Swamy Temple, Vemulawada | Telangana | PRIMARY_HOMEPAGE |
| 162 | 238 | Sri Lakshmi Narasimha Swamy Temple, Dharmapuri | Telangana | PRIMARY_HOMEPAGE |
| 163 | 239 | Kaleshwara Mukteswara Swamy Temple, Kaleshwaram | Telangana | PRIMARY_HOMEPAGE, PRIMARY_DNS_FAILURE |
| 164 | 240 | Chaya Someswara Temple, Panagal | Telangana | PRIMARY_TIMEOUT |
| 165 | 241 | Edupayala Vana Durga Bhavani Temple | Telangana | PRIMARY_HOMEPAGE, PRIMARY_TLS_FAILURE, SUPP_ALL_HOMEPAGE |
| 166 | 242 | Sri Manjunatha Temple, Dharmasthala | Karnataka | PRIMARY_HOMEPAGE |
| 168 | 244 | Udupi Sri Krishna Matha | Karnataka | PRIMARY_HOMEPAGE |
| 169 | 245 | Mahabaleshwar Temple, Gokarna | Karnataka | PRIMARY_HOMEPAGE, PRIMARY_DNS_FAILURE |
| 170 | 246 | Sri Mookambika Temple, Kollur | Karnataka | PRIMARY_HOMEPAGE |
| 171 | 247 | Sringeri Sharadamba Temple | Karnataka | PRIMARY_HOMEPAGE |
| 173 | 249 | Lakshmi Devi Temple, Doddagaddavalli | Karnataka | PRIMARY_HOMEPAGE |
| 174 | 250 | Varanga Kere Basadi | Karnataka | PRIMARY_HOMEPAGE |
| 175 | 251 | Amrutesvara Temple, Amruthapura | Karnataka | PRIMARY_HOMEPAGE |
| 176 | 252 | Mahadeva Temple, Itagi | Karnataka | PRIMARY_HOMEPAGE |
| 177 | 253 | Trikuteshwara Temple, Gadag | Karnataka | PRIMARY_HOMEPAGE |
| 178 | 254 | Banashankari Amma Temple, Badami | Karnataka | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 179 | 255 | Kudalasangama Basavanna Temple | Karnataka | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 180 | 256 | Sree Padmanabhaswamy Temple | Kerala | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 181 | 257 | Guruvayur Sri Krishna Temple | Kerala | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 182 | 258 | Vadakkunnathan Temple, Thrissur | Kerala | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 183 | 259 | Sabarimala Sree Dharma Sastha Temple | Kerala | PRIMARY_HOMEPAGE, PRIMARY_ACCESS_RESTRICTED_401_403 |
| 185 | 261 | Vaikom Mahadeva Temple | Kerala | PRIMARY_HOMEPAGE |
| 187 | 263 | Ananthapura Lake Temple | Kerala | PRIMARY_HOMEPAGE |
| 188 | 264 | Aranmula Parthasarathy Temple | Kerala | PRIMARY_HOMEPAGE |
| 191 | 267 | Arunachaleswarar Temple, Tiruvannamalai | Tamil Nadu | PRIMARY_HOMEPAGE |
| 192 | 268 | Ekambareswarar Temple, Kanchipuram | Tamil Nadu | PRIMARY_HOMEPAGE |
| 193 | 269 | Kailasanathar Temple, Kanchipuram | Tamil Nadu | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 194 | 270 | Nataraja Temple, Chidambaram | Tamil Nadu | PRIMARY_HOMEPAGE |
| 195 | 271 | Airavatesvara Temple, Darasuram | Tamil Nadu | SUPP_HTTP |
| 196 | 272 | Brihadisvara Temple, Gangaikonda Cholapuram | Tamil Nadu | SUPP_HTTP |
| 197 | 273 | Jambukeswarar Temple, Thiruvanaikaval | Tamil Nadu | PRIMARY_HOMEPAGE |
| 199 | 275 | Dhandayuthapani Swamy Temple, Palani | Tamil Nadu | PRIMARY_HOMEPAGE |
| 200 | 276 | Subramaniya Swamy Temple, Tiruchendur | Tamil Nadu | PRIMARY_HOMEPAGE |
| 201 | 277 | Andal Rengamannar Temple, Srivilliputhur | Tamil Nadu | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 202 | 278 | Nellaiappar Temple, Tirunelveli | Tamil Nadu | PRIMARY_HOMEPAGE |
| 203 | 279 | Karpaga Vinayagar Temple, Pillayarpatti | Tamil Nadu | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 204 | 280 | Vijayalaya Choleeswaram Temple, Narthamalai | Tamil Nadu | PRIMARY_TIMEOUT, SUPP_HTTP |
| 205 | 281 | Manakula Vinayagar Temple, Puducherry | Puducherry | PRIMARY_HOMEPAGE |
| 206 | 282 | Vedapureeswarar Temple, Puducherry | Puducherry | PRIMARY_HOMEPAGE, PRIMARY_CONNECTION_REFUSED |
| 207 | 283 | Thirukameswarar Temple, Villianur | Puducherry | PRIMARY_HOMEPAGE, PRIMARY_CONNECTION_REFUSED, SUPP_ALL_HOMEPAGE |
| 208 | 284 | Darbaranyeswarar Temple, Thirunallar | Puducherry | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 209 | 285 | Karaikal Ammaiyar Temple, Karaikal | Puducherry | PRIMARY_HOMEPAGE |
| 210 | 286 | Puthalam Temple, Mahe | Puducherry | IMG_PENDING, PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 213 | 289 | Adyapeath Temple | West Bengal | IMG_PENDING, PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 214 | 290 | Tarapith Tara Temple | West Bengal | PRIMARY_HOMEPAGE |
| 216 | 292 | Hangseshwari Temple | West Bengal | PRIMARY_HOMEPAGE |
| 217 | 293 | Ananta Vasudeva Temple, Bansberia | West Bengal | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 218 | 294 | Nandikeshwari Temple | West Bengal | IMG_LIMITED(720x450), PRIMARY_HOMEPAGE |
| 219 | 295 | Bakreshwar Temple | West Bengal | PRIMARY_HOMEPAGE |
| 220 | 296 | Kankalitala Temple | West Bengal | PRIMARY_HOMEPAGE |
| 221 | 297 | Akalipur Gupteswari Kali Temple | West Bengal | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 222 | 298 | Attahas Shakti Peetha | West Bengal | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 223 | 299 | Nalateswari Temple | West Bengal | IMG_LIMITED(1280x576), PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 224 | 300 | Kiriteswari Temple | West Bengal | IMG_LIMITED(1280x543), PRIMARY_HOMEPAGE |
| 225 | 301 | Bargabhima Temple | West Bengal | PRIMARY_HOMEPAGE |
| 226 | 302 | Jatar Deul Temple | West Bengal | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 227 | 303 | Jalpesh Temple | West Bengal | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 228 | 304 | Jatileswar Temple | West Bengal | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 229 | 305 | Trisrota Bhramari Devi Temple | West Bengal | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 230 | 306 | Baneswar Shiva Temple | West Bengal | SUPP_HTTP |
| 231 | 307 | Kamteswari Temple | West Bengal | PRIMARY_HOMEPAGE, SUPP_HTTP |
| 233 | 309 | Siddheswari Kali Bari | West Bengal | PRIMARY_HOMEPAGE |
| 235 | 311 | Siddhanath Shiva Temple | West Bengal | SUPP_ALL_HOMEPAGE |
| 236 | 312 | Kalyaneshwari Temple | West Bengal | PRIMARY_HOMEPAGE |
| 237 | 313 | Ghagar Buri Chandi Temple | West Bengal | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 238 | 314 | Begunia Group of Four Ancient Temples | West Bengal | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 239 | 315 | Nava Kailash: 108 Shiva Temples | West Bengal | PRIMARY_HOMEPAGE |
| 240 | 316 | Brindabanchandra Jiu Temple Complex | West Bengal | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 241 | 317 | Ichhai Ghosher Deul | West Bengal | SUPP_HTTP, FACTUAL_CAVEAT |
| 243 | 319 | Sareswar–Saileswar Twin Shiva Temples | West Bengal | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 244 | 320 | Nilamadhab Temple, Bamira | West Bengal | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE, FACTUAL_CAVEAT |
| 245 | 321 | Radha Govinda Mandir, Cheliyama | West Bengal | SUPP_ALL_HOMEPAGE |
| 246 | 322 | Durga Temple, Para | West Bengal | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 247 | 323 | Shiva Temple, Kroshjuri | West Bengal | SUPP_ALL_HOMEPAGE |
| 248 | 324 | Mahesh Jagannath Temple | West Bengal | PRIMARY_HOMEPAGE |
| 249 | 325 | Radha Govinda Jiu Temple, Antpur | West Bengal | SUPP_ALL_HOMEPAGE |
| 250 | 326 | Madan Gopal Jiu Temple, Mellak | West Bengal | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 251 | 327 | Lingaraj Temple | Odisha | SUPP_HTTP |
| 253 | 329 | Parasurameswar Temple | Odisha | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 254 | 330 | Ananta Vasudeva Temple, Bhubaneswar | Odisha | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 255 | 331 | Vaital Deula Temple | Odisha | PRIMARY_HOMEPAGE |
| 257 | 333 | Biraja Devi Temple | Odisha | IMG_LIMITED(800x532), PRIMARY_HOMEPAGE |
| 258 | 334 | Tara Tarini Temple | Odisha | SUPP_HTTP |
| 259 | 335 | Kichakeswari Temple | Odisha | SUPP_ALL_HOMEPAGE |
| 260 | 336 | Samaleswari Temple | Odisha | SUPP_ALL_HOMEPAGE |
| 263 | 339 | Basukinath Temple | Jharkhand | PRIMARY_TLS_FAILURE |
| 264 | 340 | Chhinnamasta Temple, Rajrappa | Jharkhand | PRIMARY_HOMEPAGE |
| 265 | 341 | Tanginath Dham Temple | Jharkhand | IMG_PENDING, PRIMARY_HOMEPAGE, FACTUAL_CAVEAT |
| 266 | 342 | Dewri Temple | Jharkhand | PRIMARY_HOMEPAGE |
| 267 | 343 | Bhadrakali Temple, Itkhori | Jharkhand | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 268 | 344 | Amreshwar Dham Temple | Jharkhand | FACTUAL_CAVEAT |
| 269 | 345 | Mundeshwari Devi Temple | Bihar | SUPP_HTTP |
| 271 | 347 | Ajgaibinath Temple | Bihar | PRIMARY_HOMEPAGE |
| 272 | 348 | Baba Koteshwarnath Temple | Bihar | IMG_PENDING, FACTUAL_CAVEAT |
| 273 | 349 | Indradamneshwar Mahadev Temple (Ashok Dham) | Bihar | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 274 | 350 | Somnath Temple, Prabhas Patan | Gujarat | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 277 | 353 | Shamlaji Temple | Gujarat | PRIMARY_HOMEPAGE |
| 278 | 354 | Sun Temple, Modhera | Gujarat | SUPP_HTTP |
| 284 | 360 | Saptakoteshwar Temple | Goa | PRIMARY_HOMEPAGE |
| 287 | 363 | Salasar Balaji Temple | Rajasthan | IMG_PENDING_DEMOTED_BRANDING |
| 288 | 364 | Khatu Shyamji Temple | Rajasthan | PRIMARY_HOMEPAGE |
| 289 | 365 | Mehandipur Balaji Temple | Rajasthan | IMG_LIMITED(770x578), PRIMARY_HOMEPAGE |
| 290 | 366 | Govind Dev Ji Temple | Rajasthan | PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 291 | 367 | Sheetla Mata Temple | Haryana | IMG_PENDING, PRIMARY_HOMEPAGE, PRIMARY_DNS_FAILURE |
| 292 | 368 | Devi Talab Temple | Punjab | PRIMARY_HOMEPAGE |
| 293 | 369 | Ram Tirath Valmiki Temple | Punjab | PRIMARY_HOMEPAGE, PRIMARY_ACCESS_RESTRICTED_401_403 |
| 295 | 371 | Mahabhairab Temple | Assam | IMG_LIMITED(720x540), PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 296 | 372 | Bhairabi Temple | Assam | IMG_LIMITED(892x421), PRIMARY_HOMEPAGE |
| 297 | 373 | Gupteswar Devalaya | Assam | IMG_LIMITED(720x494), PRIMARY_HOMEPAGE, FACTUAL_CAVEAT |
| 298 | 374 | Rudrapada Temple | Assam | IMG_PENDING, PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE |
| 299 | 375 | Dimapur Kalibari | Nagaland | PRIMARY_HOMEPAGE |
| 300 | 376 | Somnath Mahadev Temple, Dabhel | Dadra and Nagar Haveli and Daman and Diu | IMG_PENDING, PRIMARY_HOMEPAGE, SUPP_ALL_HOMEPAGE, FACTUAL_CAVEAT |
