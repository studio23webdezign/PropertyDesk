# Sprint 6 — PropertyDesk API Foundation

## Objective

Create the backend foundation for a unified PropertyDesk API. The Android app will consume one stable API while independent connectors retrieve permitted information from official South African sources.

## Implemented

- FastAPI project isolated under `backend/`.
- Versioned endpoints: health, persisted source listing and resource search.
- Server-side Supabase REST adapter using `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` from environment variables.
- Resource search with category filtering, pagination and sanitised plain-text query.
- Safe generic 503 responses when database configuration or connectivity is unavailable.
- Pydantic response contracts for health, sources and resources.
- Independent connector protocol and registry with duplicate source ID protection.
- API, database adapter and registry tests.
- Dedicated GitHub Actions backend test workflow.
- Local setup, endpoint, credential and security documentation.

## Dedicated Supabase project

- Name: `PropertyDesk`
- Project ref: `jlvovgyygnfplgcmtppt`
- Region: `sa-east-1`
- Status: `ACTIVE_HEALTHY`

The project is separate from existing Supabase projects. No provider source data has been seeded yet.

## Database schema

Initial migrations create:

1. `pd_sources` — provider and source metadata.
2. `pd_resources` — standardised resource catalogue and search vector.
3. `pd_documents` — document URLs, access and reuse metadata.
4. `pd_resource_versions` — retrieval/version history.
5. `pd_retrieval_runs` — connector execution history.
6. `pd_geographic_areas` — national/provincial/municipal/suburb hierarchy.
7. `pd_resource_geographic_coverage` — resource-to-area relationships.

All seven tables have RLS enabled. Direct table privileges are revoked from `anon` and `authenticated`; the backend `service_role` has the required table privileges. The timestamp trigger function is not executable by public, anon or authenticated roles.

## Deliberately not enabled yet

- No live source connector is registered.
- No production source records are seeded.
- No Supabase service-role key is stored in GitHub or the Android application.
- No restricted deeds/owner information, paid provider APIs or access-control bypasses.
- No production Render deployment claim.

## Architecture and data rules

1. Each provider implements the shared connector contract independently.
2. Connectors separate metadata discovery from network retrieval.
3. Records preserve original source URL, access classification, reuse permission, retrieval timestamp, verification timestamp, geographic scope and attribution.
4. Retrieval time is not verification time.
5. Provider terms, rate limits, copyright and privacy requirements must be respected.
6. The Android application will consume the unified API and retain an offline Room cache.

## Acceptance checks

- [x] API health endpoint responds with service identity and API version.
- [x] Source endpoint reads persisted source records.
- [x] Resource search endpoint supports query, category and pagination.
- [x] API returns safe 503 responses when database configuration is unavailable.
- [x] Connector registry rejects duplicate source IDs.
- [x] GitHub Actions installs dependencies and passes API/database adapter tests.
- [x] Supabase schema migrations applied and all seven tables verified.
- [x] RLS enabled and table/function permissions verified.
- [ ] Render environment configuration and deployment.
- [ ] Deployed health endpoint and database-backed routes verified.
- [ ] First official source connector selected and reviewed for access/reuse conditions.

## Next work

Complete Render deployment configuration without committing secrets, verify the live health endpoint and database-backed endpoints, then select and implement the first official-government connector after reviewing source terms and reuse conditions.
