# PropertyDesk API

The unified backend for the PropertyDesk Android application. Independent source connectors retrieve permitted information from official providers, normalise it, retain provenance and access conditions, and expose it through stable API contracts.

## Sprint 6 foundation

- FastAPI application with versioned routes under `/api/v1`.
- Supabase PostgreSQL schema for sources, resources, documents, versions, retrieval runs and geographic coverage.
- Server-side Supabase REST adapter; privileged key is read only from server environment variables.
- Source listing and resource search endpoints backed by the database.
- Independent connector protocol and registry.
- Automated API and database-adapter tests.
- Disposable PostgreSQL 17 integration suite that applies migrations 0001–0007 and tests schema constraints, RLS, triggers, persistence RPCs and durable ingestion queue behavior.

## Run locally

Python 3.11 or newer is required.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
export SUPABASE_URL="https://YOUR_PROJECT_REF.supabase.co"
export SUPABASE_SERVICE_ROLE_KEY="YOUR_SERVER_ONLY_SERVICE_ROLE_KEY"
export PROPERTYDESK_ADMIN_TOKEN="A_RANDOM_SECRET_WITH_AT_LEAST_32_CHARACTERS"
uvicorn app.main:app --reload
```

Never commit real credentials. Configure these as encrypted environment variables in the backend hosting service. Do not put the service-role key or administrator token in the Android application.

OpenAPI documentation is available at `/docs`.

## API endpoints

- `GET /api/v1/health` — liveness check; does not require the database.
- `GET /api/v1/sources` — persisted source records.
- `POST /api/v1/admin/sources` — administrator-only source metadata registration.
- `GET /api/v1/resources?q=sectional%20titles` — full-text resource search.
- `GET /api/v1/resources?category=Legislation&limit=20&offset=0` — category filter and pagination.

### Source onboarding

The source-registration endpoint requires:

`Authorization: Bearer YOUR_PROPERTYDESK_ADMIN_TOKEN`

The request body contains a stable `source_id`, display name, category, HTTPS `base_url`, access mode, exact `allowed_domains`, optional terms and attribution text, and a minimum request interval. The base URL hostname must be included in the allow-list. Wildcards, embedded URL credentials, non-HTTPS URLs and non-standard ports are rejected.

Successful registration creates a `planned` catalogue record. The connector runner refuses to retrieve from `planned`, `degraded` or `disabled` sources; only `preview` and `active` catalogue statuses are runnable. Registration does not register a connector in the runtime registry, trigger a retrieval, grant reuse rights, or mark the source verified. A separate human approval step must move a source to `preview` or `active` after provider terms, access conditions and reuse permissions are reviewed. The admin token must be at least 32 characters, stay server-side, and be rotated if exposed.

Resource search accepts `q`, `category`, `limit` (1–100) and `offset`. The backend sanitises search text before passing it to PostgREST.

If the database is not configured or cannot be reached, data endpoints return a generic 503 response without leaking credentials or internal connection details. The health endpoint remains available.

## Database integration tests

The GitHub Actions API workflow starts a fresh PostgreSQL 17 service for each run. The integration suite applies migrations 0001–0007 to that disposable database and exercises the actual PostgreSQL schema, version RPC, atomic resource/document persistence RPC, and durable ingestion queue, including rollback, lease recovery and concurrent claims. It does not connect to Supabase or require production secrets. Locally, install the development dependencies and set TEST_DATABASE_URL to a disposable PostgreSQL database before running `python -m pytest -q`; without that variable, only the integration tests are skipped.

## Database security

- The dedicated Supabase project is managed independently from other projects.
- All PropertyDesk data tables, including provider records and ingestion jobs, have Row Level Security enabled.
- Direct table privileges are revoked from `anon` and `authenticated`.
- Table privileges are granted to `service_role` for server-side backend use only.
- The timestamp trigger function cannot be executed by `anon` or `authenticated`.
- Migrations `0004` and `0005` harden function search paths and add atomic resource/document persistence. Migration `0006` adds real Treasury provider records. Migration `0007` adds a server-role-only durable job queue and an atomic `SKIP LOCKED` claim function; migration `0008` keeps insert/update counters consistent when a worker lease expires.
- No real project key is stored in source control.
- No public connector data is seeded until its source, access conditions and reuse rules have been reviewed.

## Data integrity rules

Every resource should retain its original source URL, access classification, reuse permission, retrieval timestamp, verification timestamp, geographic scope and source attribution. Retrieval time is not the same as verification time. Connector resource and document metadata are persisted in one database transaction through the atomic upsert RPC. Document metadata is matched by parent resource and document URL because the schema intentionally permits multiple documents per resource. Private property-owner information and restricted services are out of scope.

## Durable ingestion worker (Sprint 10 — free-tier operation)

The National Treasury connector enforces a per-dataset safety cap of **250,000 records per ingestion job**. If the provider reports more records (or a one-record probe confirms more pages when no total is supplied), the run is marked `partial` and records the truncated dataset. Raise this limit only with matching pagination and truncation tests; a new sync starts at page 1 and uses stable-key upserts to avoid duplicate rows.

Treasury sync requests are accepted by the admin API and return HTTP 202 with a job ID. The worker processes bounded provider pages, upserts each page, then persists the next-page checkpoint. Replayed pages are safe because provider records use a stable unique key. Insert/update counts are classified from the existing-key snapshot before each upsert; if a process dies after the database write but before its checkpoint, a replay can classify that row as an update. Treat the split as operational reporting, not an audit-grade ledger.

The scheduled worker runs through GitHub Actions, not a paid Render Cron Job or Render Background Worker. The workflow `.github/workflows/propertydesk-ingestion.yml` runs every 15 minutes. It checks out the repository, installs the backend package, and runs one bounded batch:

```bash
cd backend && python -m app.worker --once --max-pages 10
```

Add these repository Actions secrets under **Settings → Secrets and variables → Actions**:

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`

The service-role key is used only by the hosted worker and must never be committed or placed in the Android app. The workflow requires no Render billing or paid Render worker. Both scheduled runs and manual dispatch require the workflow file to exist on the repository's default branch. Until it is merged there, the workflow is configured but inactive; no merge is being performed without explicit approval. After its first run, manual dispatch can target a selected branch. GitHub may delay scheduled runs during periods of high load; the durable queue and page checkpoints allow later runs to resume.

Job status is available through the admin-only `GET /api/v1/admin/ingestion-jobs/{job_id}` endpoint. The worker does not require the admin token.

## Hosting and rollout

The existing free Render web service remains the API preview host. No paid Render resources are defined by this project. Keep production deployment, PR merges and Android app changes behind explicit approval.
