# PropertyDesk API

The unified backend for the PropertyDesk Android application. Source connectors will retrieve permitted public information from official providers, normalise it, retain provenance and access conditions, and expose it through stable API contracts.

## Sprint 6 foundation

- FastAPI application with versioned routes under `/api/v1`.
- Health endpoint for deployment checks.
- Source registry endpoint. It returns an empty collection until a connector is implemented and registered; no placeholder sources are presented as live.
- Connector protocol and registry with duplicate-ID protection.
- Automated API contract tests.

## Run locally

Python 3.11 or newer is required.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
uvicorn app.main:app --reload
```

OpenAPI documentation is available at `/docs`.

## Endpoints

- `GET /api/v1/health` — service health.
- `GET /api/v1/sources` — registered source metadata.

## Data and security rules

- Do not put provider credentials, Supabase service-role keys, or other secrets in the Android app or source control.
- A connector must respect provider terms, robots/access controls, rate limits, copyright and personal-information requirements.
- Store source URL, retrieval timestamp, verification status, access classification and reuse restrictions with each record.
- Retrieval time is not the same as verification time.
- Do not expose private property-owner information.
- Paid or authenticated provider services remain subject to the provider's access requirements.
- No connector is considered live until it has been implemented, tested against its source and explicitly registered.

## Planned next steps

1. Add persistent source/resource models and migrations.
2. Add database configuration using environment variables.
3. Implement the first official-government connector after source and reuse-policy review.
4. Add search and resource endpoints backed by stored records.
5. Add scheduled refresh and change detection.

Database integration is intentionally not enabled in this foundation commit. The API starts without credentials or paid services.
