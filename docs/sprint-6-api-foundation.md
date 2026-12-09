# Sprint 6 — PropertyDesk API Foundation

## Objective

Create the backend foundation for a unified PropertyDesk API. The Android app will consume one stable API while independent connectors retrieve permitted information from official South African sources.

## Implemented in this foundation

- FastAPI project isolated under `backend/`.
- Versioned route namespace at `/api/v1`.
- Health endpoint at `GET /api/v1/health`.
- Source metadata endpoint at `GET /api/v1/sources`.
- Pydantic response contracts for health and source metadata.
- Connector protocol and in-memory registry.
- Duplicate source ID protection.
- Pytest API and registry tests.
- Dedicated GitHub Actions backend test workflow.
- Local setup and security guidance in `backend/README.md`.

## Deliberately not enabled yet

- No database connection or Supabase credentials.
- No source connector is registered as active.
- No live external scraping or provider requests.
- No property-owner or restricted deeds information.
- No API key, paid provider or login requirement.
- No production deployment claim.

The empty source registry is intentional. It prevents the app or API from presenting unimplemented sources as available.

## Architecture decisions

1. Each provider will implement the shared connector contract independently.
2. Connectors expose metadata separately from network retrieval.
3. All records must preserve original source URL, access classification, retrieval timestamp, verification timestamp, geographic scope and reuse restrictions.
4. Retrieval time must never be treated as verification time.
5. Provider access controls, terms, rate limits, copyright and privacy requirements must be respected.
6. The Android application will eventually consume the unified API and retain an offline Room cache.

## Acceptance checks

- [x] API health endpoint responds with service identity and API version.
- [x] Source endpoint returns a valid empty list before connectors are registered.
- [x] Registry returns registered source metadata.
- [x] Duplicate connector IDs are rejected.
- [x] GitHub Actions installs backend dependencies and runs tests.
- [ ] Database schema and migration strategy reviewed.
- [ ] First official source connector selected and reviewed for access/reuse conditions.
- [ ] Deployment configuration and environment variables reviewed.
- [ ] API deployed and health-checked on Render.

## Next work

Continue Sprint 6 with database schema design, environment-based configuration, resource/source contracts and a local integration-test setup. Add Supabase only after the schema and security model are reviewed; keep privileged keys exclusively on the server.
