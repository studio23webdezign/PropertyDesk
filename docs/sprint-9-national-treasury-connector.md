# Sprint 9 — National Treasury Live Data Integration

## Objective

Make PropertyDesk retrieve and persist genuine South African municipal information from the National Treasury Municipal Finance API. This sprint moves beyond catalogue discovery to a usable live-data path.

## Provider

- Provider: National Treasury Municipal Finance Data / Municipal Money.
- API: https://municipaldata.treasury.gov.za/api
- API documentation: https://municipaldata.treasury.gov.za/docs
- Terms and use guidance: https://municipalmoney.gov.za/help
- Access: public JSON GET API over HTTPS.
- Update cycle: quarterly snapshots; each cube model exposes its own `last_updated` value.
- Coverage: metro, district and local municipalities.
- Data includes municipal identities and contact/location context, income and expenditure, capital acquisition, financial position, repairs and maintenance, grants, audit opinions and UIFW expenditure.

## Implemented in this branch

### Live provider connector

- Discover the live cube catalogue through the allow-listed HTTPS client.
- Fetch cube models and retain the provider's `last_updated` reporting metadata.
- Fetch real fact records with provider-side municipality and financial-year filters.
- Paginate using the API's page and pagesize parameters.
- Restrict fact retrieval to an explicit set of Treasury cubes and a maximum of 100,000 rows per cube per admin sync. If the provider reports more rows (or a probe finds another page when no total is supplied), the run is marked partial and the affected cube is listed in truncated_datasets; it is never reported as fully succeeded.
- Use a smaller page size and batch writes to Supabase.
- Preserve the original provider record JSON, source URL, dataset, retrieval run and source update label.
- Use stable dimensional keys so a changed amount refreshes the existing fact instead of creating a second record.

### Supabase persistence

- Add `pd_provider_records` for raw, real provider records and normalized query fields.
- Keep RLS enabled.
- Deny direct `anon` and `authenticated` table access; grant the server-only `service_role` required access.
- Seed National Treasury as a `preview` source with the exact API hostname allow-list.
- No mock/test fixture records are inserted into this table.

### API endpoints

- `POST /api/v1/admin/sources/national-treasury-municipal-finance/sync`
  - Requires the configured PropertyDesk admin bearer token.
  - Discovers and stores the live cube catalogue.
  - Optionally retrieves the real municipalities dataset.
  - Optionally retrieves one or more supported fact datasets for a known municipality code and optional financial year.
  - Writes a retrieval-run record and returns counts, source update labels, and an explicit completeness result (succeeded or partial) with any capped datasets.
- `GET /api/v1/municipalities`
  - Reads persisted Treasury municipality records, with optional name and province filters.
- `GET /api/v1/municipalities/{municipality_code}/finance`
  - Reads persisted real financial and audit records for one municipality, with dataset and financial-year filters.

## First real-data workflow

1. Deploy the reviewed backend branch to a non-production/preview service with the server-side Supabase credentials and admin token configured.
2. Call the admin sync endpoint with `include_municipalities=true` to fetch the live municipality directory.
3. Find the actual municipality code in the returned records.
4. Call the sync endpoint again with that code and datasets such as `incexp_v2`, `capital_v2`, `financial_position_v2`, `repmaint_v2`, `grants_v2` and `audit_opinions`.
5. Verify the records through the public PropertyDesk API read endpoints and compare sample totals with Treasury's published reports.

No municipality code is assumed or fabricated. A code must come from Treasury's actual municipality dataset before financial fact retrieval is allowed.

## Data interpretation

- Monetary amounts are integer South African Rand values.
- Preserve amount type (actual, budget, audited, etc.), financial year and period. Never combine unlike amount types or reporting periods.
- Null or missing provider values must remain distinguishable from confirmed zero values in the raw payload.
- Treasury warns that completeness depends on municipal submissions and that published reports represent snapshots; display provider update labels and retrieval timestamps.
- Municipal financial data is contextual evidence, not a property valuation, title record, rates account, or guarantee of service quality.

## Current operational state

- Migration `0006_treasury_provider_records.sql` has been applied to the configured Supabase project.
- The Treasury source is registered with `preview` status.
- RLS and server-only grants were verified.
- Preview ingestion has been run against real Treasury data: 292 municipality records and 58,700 eThekwini financial/audit records were verified in Supabase. Two cubes reached the former 25,000-row cap, so those datasets must be re-synced with the improved connector before their completeness can be assessed.
- The new sync code is on this branch and has not been deployed to Render.
- No scheduled ingestion, Android integration, PR merge or production deployment is enabled.

## Remaining work

1. Get the pagination/completeness tests and full CI suite green.
2. Re-sync eThekwini's two formerly capped cubes and confirm whether the new 100,000-row cap is sufficient.
3. Review the code and migration together.
4. Deploy to the isolated preview service only after explicit approval.
5. Continue municipality-scoped ingestion only after completeness is verified.
