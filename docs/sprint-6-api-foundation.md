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

## Active deployment and Supabase project

- Active Supabase project ref: `fpixbbqrsvrhhdniuvwi`.
- Supabase project URL: `https://fpixbbqrsvrhhdniuvwi.supabase.co`.
- Render service: `propertydesk-api`.
- Render URL: `https://propertydesk-api.onrender.com`.
- Render deployment: `dep-dcct01q9lscs73bjge1g` — status `live`.
- Deployed commit: `ca363c8792ab0a62097bff24e6c9122f41f70cbd`.
- Render region: Frankfurt; plan: Free.

No credentials or secret values belong in this repository. The Supabase server key must remain in Render environment variables and must never be exposed to the Android app.

The old Supabase project ref previously documented here is no longer the active PropertyDesk target.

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
- No production source records have been seeded.
- No Supabase service-role key is stored in GitHub or the Android application.
- No restricted deeds/owner information, paid provider APIs or access-control bypasses.
- The Render service is deployed, but the public health and database-backed endpoints still require an independent smoke-test confirmation before Sprint 6 is marked fully verified.

## Architecture and data rules

1. Each provider implements the shared connector contract independently.
2. Connectors separate metadata discovery from network retrieval.
3. Records preserve original source URL, access classification, reuse permission, retrieval timestamp, verification timestamp, geographic scope and attribution.
4. Retrieval time is not verification time.
5. Provider terms, rate limits, copyright and privacy requirements must be respected.
6. The Android application will consume the unified API and retain an offline Room cache.

## Acceptance checks

- [x] API health route implemented.
- [x] Source endpoint reads persisted source records.
- [x] Resource search endpoint supports query, category and pagination.
- [x] API returns safe 503 responses when database configuration is unavailable.
- [x] Connector registry rejects duplicate source IDs.
- [x] GitHub Actions installs dependencies and passes API/database adapter tests.
- [x] Supabase schema migrations applied and all seven tables verified.
- [x] RLS enabled and table/function permissions verified.
- [x] Render service configured and deployment reached `live`.
- [ ] Public health endpoint smoke-tested.
- [ ] Database-backed source and resource endpoints smoke-tested against the active Supabase project.
- [ ] First official source connector implemented and reviewed for access/reuse conditions.

## Next work

Complete the public Render endpoint smoke tests, then proceed with Sprint 7 connector framework and the first source integration only after confirming the provider's official endpoint and reuse terms.
