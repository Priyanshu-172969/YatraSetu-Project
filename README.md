# YatraSetu

### Bharat's Temple Heritage Explorer & Pilgrimage Planner

[![CI](https://github.com/Priyanshu-172969/YatraSetu-Project/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Priyanshu-172969/YatraSetu-Project/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-black?logo=flask)
![MySQL](https://img.shields.io/badge/MySQL-8.0%2B-4479A1?logo=mysql&logoColor=white)
![Project status](https://img.shields.io/badge/Status-Active%20Development-2E7D5B)

YatraSetu is a research-led web application for exploring India's temple heritage and organising personal pilgrimage itineraries. It brings together a structured temple catalogue, historical and architectural context, visitor-planning information, source references, image credits, saved places, and account-based trip planning in one Flask application.

The project has evolved from a general Indian destination explorer into a focused **Bharat Temple Heritage Platform**. Its current catalogue contains **300 active temples across 32 of India's 36 States and Union Territories**, supported by a multi-user application, a MySQL data model, a documented image registry, automated tests, and a GitHub Actions CI pipeline.

> **Project status:** YatraSetu is under active development. This README documents the committed implementation on `main` as it stands today. It distinguishes implemented features from integrations and data areas that still require configuration or further work.

---

## Contents

- [Product overview](#product-overview)
- [Temple catalogue](#temple-catalogue)
- [Research, sources, and media](#research-sources-and-media)
- [Application features](#application-features)
- [Technology stack](#technology-stack)
- [Architecture](#architecture)
- [Database](#database)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Database setup and data import](#database-setup-and-data-import)
- [Running the application](#running-the-application)
- [Tests and continuous integration](#tests-and-continuous-integration)
- [Known limitations and current priorities](#known-limitations-and-current-priorities)
- [Project documentation](#project-documentation)

## Product overview

YatraSetu is designed to make temple heritage easier to discover and pilgrimage planning easier to organise. Visitors can explore temples by name, region, state, and category; open individual temple records for contextual information; save places to an account; and build multi-stop trips.

The product combines three related areas:

1. **Heritage discovery:** a structured, region-aware catalogue with temple descriptions, traditions, visitor information, and references.
2. **Personal planning:** saved destinations, private itineraries, trip stops, notes, and account-level planning history.
3. **Data transparency:** explicit image attribution, source registers, documented research caveats, and clear limitations where information or media is not yet available.

## Temple catalogue

The active catalogue is organised into four research and expansion phases. `serial_no` is the public-facing catalogue order; `destination_id` is the stable internal identifier used by application routes and database relationships. The two identifiers must not be treated as interchangeable.

| Phase | Coverage | Catalogue serials | Records |
|---|---|---:|---:|
| Phase 1 | Northern India | 1–70 | 70 |
| Phase 2 | Central India, Maharashtra, island territories, and Northeast India | 71–140 | 70 |
| Phase 3 | Southern India | 141–210 | 70 |
| Phase 4 | West Bengal and other regional additions | 211–300 | 90 |
| **Total** | **32 represented States/UTs** | **1–300** | **300** |

The catalogue includes a range of temple traditions and architectural contexts, including Shaiva, Vaishnava, Shakta and Devi, Jain, Buddhist, Sun, rock-cut and cave, and historic temple sites. Records are not limited to the most widely known pilgrimage destinations; regional shrines and less widely documented heritage sites are also represented.

Each active temple has a core record and a corresponding detail record. The core dataset stores its serial number, permanent ID, name, locality, district, State/UT, category, phase, region group, and tradition. The detail dataset contains:

- Historical, cultural, and architectural description.
- Best time to visit and practical travel context.
- Major attractions and visitor information.
- Entry-fee and opening-hours notes where available.
- Primary and supporting source URLs.
- Local languages.

Four States/UTs are not yet represented in the active 300-temple catalogue: **Chandigarh, Ladakh, Lakshadweep, and Mizoram**. Separate excluded-record and future-phase datasets are retained so that research and scope decisions are not silently lost.

## Research, sources, and media

### Research and source quality

The catalogue is backed by temple-specific research records and source references. Quality work has been carried out in successive audits covering record consistency, descriptions, source links, disputed historical claims, visitor policies, and image accuracy.

The Phase 6.4 source audit tracked **650 unique URLs**. At the time of that audit, 562 were classified as live or verified through a successful source check and no confirmed `404` or `410` URLs remained. Other URLs were affected by timeouts, TLS or DNS failures, access restrictions, or method restrictions. A failed automated request does not necessarily mean that a source is permanently unavailable, and a live URL is not, by itself, proof that every claim on a page is correct.

Where historical dates, local traditions, temple affiliations, or visitor policies remain disputed, the project records the caveat rather than presenting an uncertain claim as settled fact. Source and visitor information can change; visitors should confirm current timings, access rules, registration requirements, and fees with the relevant temple authority or official administration before travelling.

### Photographs and attribution

- **283 of 300** active catalogue records currently have verified local photographs recorded in the image registry.
- Images use permissive or public-domain licensing, with photographer, licence, and source information maintained in [`docs/IMAGE_CREDITS.md`](docs/IMAGE_CREDITS.md).
- Responsive **400 px and 800 px WebP variants** are generated and registered where available.
- **17 records** still use an honest fallback presentation while a suitable, verifiable photograph is pending. The application does not substitute an unrelated temple image merely to fill a card.
- Image metadata is stored in `static/images/destinations/image_metadata.json`; responsive variants are described in `static/images/destinations/variants.json`.

## Application features

### Discovery and browsing

- Editorial landing page and a photograph-led temple discovery experience.
- Search across temple names and location information.
- Region, State/UT, and category filtering in the destination explorer.
- Individual temple detail pages with research, visitor information, image attribution, and source references.
- **25 curated collections** that group temples by region, architectural theme, tradition, and heritage interest.
- Regional coverage summaries and catalogue statistics.
- Public information pages, a privacy page, terms page, `robots.txt`, and `sitemap.xml`.

### Traveller accounts

- Email-and-password registration and sign-in.
- Email verification, verification resend, password reset, and sign-out.
- Optional Google OpenID Connect and GitHub OAuth sign-in through Authlib, when valid provider credentials are configured.
- Account dashboard with personal trip and saved-place summaries.
- Saved destinations with a responsive save/unsave interaction.
- Profile and connected-provider management.
- Security settings, recent-authentication checks for sensitive account actions, and sign-out-all-devices/session revocation.
- Account deletion with database-side ownership handling.

### Private trip planning

- Create, view, edit, and delete personal trip plans.
- Add temple destinations as trip stops, update stop notes, remove stops, and change stop order.
- Keep trip plans, saved destinations, and stop operations scoped to the authenticated account.
- Guest-facing trip overview with sign-in prompts; trip creation and private trip data require authentication.

### Separate administration

- A dedicated administrator sign-in, configured independently of traveller accounts.
- Protected destination management routes for creating, editing, and deleting catalogue records.
- A separate view for legacy trips that have not yet been assigned to a traveller account.

### Interface and accessibility

The frontend uses a restrained **Bottle Green, Bone, and Vermillion** visual identity, with responsive layouts, editorial typography, temple photography, and custom CSS and JavaScript. Interactive elements include keyboard support and reduced-motion handling where appropriate. The Phase 6.4 browser audit recorded 59 headless Chrome checks across seven viewport sizes, with no horizontal overflow, browser-console errors, or Content Security Policy violations in that test run.

## Technology stack

| Layer | Technologies |
|---|---|
| Runtime | Python 3.13 |
| Web framework | Flask 3.1, Flask Blueprints, Jinja2 |
| Database | MySQL 8.0+, InnoDB |
| Database access | `mysql-connector-python`, parameterised SQL, transaction helpers |
| Authentication | Werkzeug password hashing, Authlib OAuth/OIDC |
| Security | Session-bound CSRF protection, MySQL-backed rate limiting, security headers, input and redirect validation |
| Frontend | HTML5, custom CSS3, vanilla JavaScript |
| Data | CSV catalogue and detail datasets, JSON image metadata |
| Quality | Python `unittest`, GitHub Actions, MySQL service container, `pip-audit` |

`requirements.txt` specifies supported dependency ranges. `requirements-lock.txt` records pinned dependency versions for repeatable installation and CI.

## Architecture

The application is organised around an app entry point, focused route Blueprints, and reusable service modules.

```text
YatraSetu-Project/
├── app.py                         # Flask application setup and shared configuration
├── config.py                      # Environment-based application configuration
├── db.py                           # MySQL connection and transaction helpers
├── blueprints/
│   ├── public.py                   # Home, discovery, destinations, collections, budgets, SEO
│   ├── auth.py                     # Registration, login, verification, reset, OAuth
│   ├── account.py                  # Dashboard, saved places, profile, security, deletion
│   ├── trips.py                    # Private trip and stop operations
│   └── admin.py                    # Separate administrator workspace
├── services/
│   ├── auth_helpers.py             # User/admin session and authorization helpers
│   ├── catalog_service.py          # Regions, curated collections, and FAQs
│   ├── email_service.py            # SMTP email delivery
│   ├── oauth_service.py            # Google and GitHub OAuth/OIDC integration
│   ├── rate_limit.py               # Persistent rate limiting
│   ├── security.py                 # Password, token, URL, and response security helpers
│   └── db_proxy.py                 # Database delegation used by routes and tests
├── templates/                      # Jinja templates for public, auth, account, admin, and trip pages
├── static/                          # CSS, JavaScript, logos, destination photographs, image metadata
├── sql/
│   ├── schema.sql                   # Canonical additive MySQL schema
│   ├── migrations/                  # Versioned SQL migrations
│   └── data_dictionary.md           # Table and column reference
├── data/
│   ├── excluded_destinations.csv    # Excluded or archived catalogue candidates
│   ├── excluded_budget_estimates.csv
│   └── future_phases/               # Research prepared for possible later expansions
├── docs/                            # Research, image credits, audits, and design/database notes
├── tests/                           # Unit, regression, security, importer, and integration tests
├── destination_core.csv             # Canonical active temple catalogue
├── destination_details.csv          # One detail record per active temple
├── budget_estimates.csv             # Explicitly limited prototype budget estimates
├── init_db.py                       # Safe database initialization
├── migrate_db.py                    # Additive V2-to-V3 database migration
├── import_data.py                   # CSV validation, dry-run, and import utility
└── requirements-lock.txt            # Pinned dependencies
```

## Database

The canonical MySQL schema contains ten InnoDB tables:

| Table | Purpose |
|---|---|
| `destination_core` | Stable temple IDs, public serial numbers, region, phase, category, and active status |
| `destination_details` | One-to-one temple descriptions, visitor notes, and source references |
| `budget_estimates` | Itemised prototype travel-budget estimates |
| `users` | Traveller accounts and session-version state |
| `oauth_accounts` | Linked Google and GitHub identities |
| `auth_tokens` | Hashed, expiring verification and password-reset tokens |
| `saved_destinations` | Traveller-owned saved temples |
| `trip_plans` | Traveller-owned itinerary headers |
| `trip_plan_destinations` | Ordered stops within a trip |
| `rate_limits` | Persistent rate-limit buckets |

The SQL schema and migration runner are designed to be additive and non-destructive. `init_db.py` creates missing schema objects; `migrate_db.py` provides dry-run, apply, and verification modes for existing V2 installations. Database changes should still be preceded by a verified backup.

## Getting started

### Prerequisites

- Python **3.13**.
- MySQL Community Server **8.0 or later**.
- Git.
- A MySQL account with the privileges needed to create and initialise the configured development database.

### 1. Clone the repository

```bash
git clone https://github.com/Priyanshu-172969/YatraSetu-Project.git
cd YatraSetu-Project
```

### 2. Create and activate a virtual environment

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-lock.txt
```

**macOS / Linux**

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-lock.txt
```

### 3. Create your local environment file

Copy the example configuration:

```powershell
Copy-Item .env.example .env
```

On macOS or Linux:

```bash
cp .env.example .env
```

Edit `.env` and configure at least the local application secret and MySQL connection:

```dotenv
APP_ENV=development
SECRET_KEY=replace-with-a-long-random-secret
APP_BASE_URL=http://127.0.0.1:5000
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_DATABASE=yatrasetu_db
MYSQL_USER=your_mysql_user
MYSQL_PASSWORD=your_mysql_password
```

Generate a suitable development secret with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Never commit `.env`, database credentials, OAuth secrets, SMTP credentials, or real production secrets.

## Configuration

### Email verification and password reset

Email verification is enabled by default. To deliver verification and password-reset messages, configure the SMTP settings in `.env` (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, and the appropriate TLS/SSL setting).

For a local-only demonstration without an SMTP server, email verification can be disabled with `REQUIRE_EMAIL_VERIFICATION=0`. Do not use that setting as a substitute for a properly configured production email service.

### Google and GitHub sign-in

OAuth support is implemented but requires credentials from the respective provider. Configure `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` for Google, or `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` for GitHub. Register the matching callback URLs:

- Google: `${APP_BASE_URL}/auth/google/callback`
- GitHub: `${APP_BASE_URL}/auth/github/callback`

Unconfigured providers are not treated as active authentication methods.

### Administrator access

The administrator workspace is separate from traveller accounts. Generate a password hash with:

```bash
python generate_admin_hash.py
```

Set `ADMIN_USERNAME` and `ADMIN_PASSWORD_HASH` in `.env`. Do not use a plain-text administrator password in application code or commit it to the repository.

### Catalogue access

`LOGIN_REQUIRED_FOR_CATALOG` defaults to `1`. In this mode, the public landing page remains available, while catalogue and planning areas require sign-in. Set it to `0` in a development environment to allow guest browsing of the catalogue.

## Database setup and data import

Start MySQL, confirm the connection values in `.env`, and run the following for a fresh local database:

```bash
# Validate CSV structure and references without accessing MySQL
python import_data.py --validate-only

# Create the configured database and any missing application tables
python init_db.py

# Inspect the proposed import inside a rolled-back transaction
python import_data.py --dry-run

# Apply the validated catalogue, detail, and budget rows
python import_data.py --apply
```

The importer validates headers, record relationships, URLs, required fields, dates, and budget arithmetic. Its default import path preserves existing records and does not silently overwrite conflicting details.

### Existing V2 database

Back up the database before migration. Then inspect and apply the additive migration:

```bash
python migrate_db.py --dry-run
python migrate_db.py --apply
python migrate_db.py --verify
```

### Updating existing temple details

The optional `--update-existing-details` flag explicitly updates existing detail rows from the current CSV. It is not part of the ordinary import path. Before using it on an existing database, take and verify a database backup, review the dry-run output, and confirm the target database:

```bash
python import_data.py --dry-run --update-existing-details
python import_data.py --apply --update-existing-details
```

Do not point development or test commands at a production database.

## Running the application

Once the database has been initialised and the data imported:

```bash
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). The administrator sign-in page is available at `/admin/login` after administrator credentials have been configured.

## Tests and continuous integration

Run tests against a dedicated, isolated test database. The database safety guard rejects unsafe database targets for live database tests.

**Windows PowerShell**

```powershell
$env:APP_ENV = 'testing'
$env:MYSQL_DATABASE = 'yatrasetu_test'
python -m unittest discover -s tests -q
```

**macOS / Linux**

```bash
export APP_ENV=testing
export MYSQL_DATABASE=yatrasetu_test
python -m unittest discover -s tests -q
```

The GitHub Actions workflow runs on pushes and pull requests to `main`. It:

1. Starts an isolated MySQL 8.0 service container.
2. Installs the pinned dependencies.
3. Validates the CSV datasets without database access.
4. Initialises the schema, runs migration verification, and imports the catalogue into the CI database.
5. Runs the automated unit and integration test suite.
6. Runs `pip-audit` against `requirements-lock.txt`.

The latest recorded comprehensive Phase 6.4 test report documents **191 tests: 190 passed, 0 failed, and 1 optional live-link test skipped**. The Phase 6.4 implementation commit passed the GitHub Actions test and dependency-audit jobs. A new CI run is triggered for commits pushed to `main`. Browser QA in the Phase 6.4 report records 59 checks across seven viewports.

## Security approach

Security controls implemented in the current application include:

- Session-bound CSRF tokens for state-changing requests.
- Werkzeug `scrypt` password hashing and constant-time credential comparisons.
- Hashed, expiring, single-use email-verification and password-reset tokens.
- MySQL-backed sliding-window rate limiting, configured to fail closed in production rather than silently switching to in-memory storage.
- Content Security Policy and additional response security headers.
- Secure session-cookie settings and production startup validation.
- Parameterised SQL queries, transaction handling, input validation, and safe redirect checks.
- Server-side ownership checks for trips, stops, and saved destinations.
- Resource limits and row-level locking around sensitive trip and saved-place operations.
- A separate administrator authentication and authorisation boundary.

These controls are implementation measures, not a security certification. Production security still depends on correct secret management, deployment configuration, database privileges, HTTPS, email-provider setup, and operational monitoring.

## Known limitations and current priorities

YatraSetu is a growing project, and the following limits are intentional and documented:

1. **Photograph coverage:** 17 of the 300 active temple records still need a suitable, verifiable, permissively licensed photograph. Those records use a fallback rather than an unrelated image.
2. **Travel budgets:** `budget_estimates.csv` currently contains 9 prototype estimates for three temple IDs (`15`, `16`, and `20`). They are not live train, bus, flight, hotel, or local-transport quotations. The other 297 active temples do not have budget estimates in the current dataset.
3. **Visitor information:** Opening hours, entry policies, seasonal access, registration requirements, and fees can change. They are not live feeds and should be rechecked with official authorities before a journey.
4. **External services:** Email delivery and Google/GitHub OAuth require valid credentials and provider configuration.
5. **Research coverage:** Some source websites restrict automated access or experience network failures. A small number of records retain explicit historical or attribution caveats pending stronger primary evidence.
6. **Geographic coverage:** The active catalogue currently represents 32 of 36 States/UTs. Chandigarh, Ladakh, Lakshadweep, and Mizoram remain outside the active catalogue.

Current improvement areas include closing the remaining image gaps, expanding carefully sourced budget coverage, continuing regional research, refreshing visitor information, and extending functional, accessibility, and browser testing as the application evolves.

## Project documentation

- [`docs/IMAGE_CREDITS.md`](docs/IMAGE_CREDITS.md) — photograph sources, photographers, licences, and image status.
- [`docs/PHASE3_SOUTHERN_TEMPLE_RESEARCH.md`](docs/PHASE3_SOUTHERN_TEMPLE_RESEARCH.md) — Phase 3 regional research.
- [`docs/PHASE4_WEST_BENGAL_AND_MISCELLANEOUS_RESEARCH.md`](docs/PHASE4_WEST_BENGAL_AND_MISCELLANEOUS_RESEARCH.md) — Phase 4 regional research.
- [`docs/PHASE5_IMAGE_AUDIT.md`](docs/PHASE5_IMAGE_AUDIT.md) — catalogue-wide image audit.
- [`docs/PHASE5_DESTINATION_DETAIL_AUDIT.md`](docs/PHASE5_DESTINATION_DETAIL_AUDIT.md) — destination-detail research audit.
- [`docs/PHASE6_QUALITY_CLOSURE_REPORT.md`](docs/PHASE6_QUALITY_CLOSURE_REPORT.md) — Phase 6 source and data-quality closure.
- [`docs/PHASE6_1_FINAL_RESEARCH_AND_QUALITY_AUDIT.md`](docs/PHASE6_1_FINAL_RESEARCH_AND_QUALITY_AUDIT.md) — Phase 6.1 research and reconciliation.
- [`docs/PHASE6_4_COMPREHENSIVE_QUALITY_AND_PRODUCT_READINESS_REPORT.md`](docs/PHASE6_4_COMPREHENSIVE_QUALITY_AND_PRODUCT_READINESS_REPORT.md) — Phase 6.4 quality, image, browser, test, and dependency audit.
- [`docs/TEMPLE_EXCLUSIONS.md`](docs/TEMPLE_EXCLUSIONS.md) — excluded and borderline catalogue records.
- [`docs/er_diagram_and_normalization.md`](docs/er_diagram_and_normalization.md) — database relationships and normalisation.
- [`sql/data_dictionary.md`](sql/data_dictionary.md) — MySQL tables, columns, and constraints.

---

## Repository

**GitHub:** [Priyanshu-172969/YatraSetu-Project](https://github.com/Priyanshu-172969/YatraSetu-Project)

Development is currently consolidated on the `main` branch. The project will continue to evolve as catalogue research, application functionality, and quality assurance progress.