# Sprint 11 — eThekwini GIS foundation

## Objective

Establish a reusable, safe ArcGIS REST discovery and ingestion foundation using eThekwini as the reference municipality. This sprint starts with catalogue discovery only; it does **not** bulk-download cadastral or zoning geometries.

## Confirmed source

- Provider: eThekwini Municipality GIS
- ArcGIS REST host: `gis.durban.gov.za`
- Primary service: `https://gis.durban.gov.za/server/rest/services/WebViewers/EXT_Cadastral/MapServer`
- Publisher service with newer ward layers: `https://gis.durban.gov.za/server/rest/services/WebViewers/External_Cadastral_Services_Publisher/MapServer`
- Boundary reference: `https://gis.durban.gov.za/server/rest/services/Hosted/Ethekwini_Municipal_Boundary/FeatureServer`

The primary cadastral service exposes addressing, cadastral, town-planning and signage layers. Key layer IDs include Parcels (17), Parcel Boundaries (18), Suburbs (19), Wards (20), Zoning (28) and SDF Landuse 2021 (29). The newer publisher service additionally lists Wards - 2026 (36), Less Formal Leases (37) and Student Accommodation (38). Layer IDs are service-specific and must never be assumed to match across services.

## Sprint 11 delivery sequence

1. Add an ArcGIS MapServer catalogue connector that reads service metadata and registers individual feature layers as PropertyDesk resources.
2. Add deterministic parsing, strict response validation, host allow-listing and tests using mocked HTTP responses.
3. Register the eThekwini GIS source in Supabase as preview only, with exact allowed host `gis.durban.gov.za`.
4. Verify discovered resource count, layer IDs, geometry types, field names, copyright/attribution text and source metadata.
5. Do not start bulk feature queries until the reuse terms and storage approach are approved.

## Store-versus-link policy

- Store: source catalogue metadata, service/layer identifiers, field schema, geometry type, extent/spatial-reference metadata, source URLs, retrieval timestamps, attribution and verification status.
- Link by default: cadastral parcel geometry, owner-related attributes, leases, valuation-roll or other sensitive/restricted property datasets, unless the provider's terms explicitly permit redistribution.
- Candidate for later storage after terms review: public municipal boundary, suburb and ward boundaries, zoning polygons and environmental overlays.
- Never infer that a publicly queryable ArcGIS layer grants redistribution rights. `Can Modify Layer` in ArcGIS metadata is not a reuse licence.
- Do not treat map display access as permission to bulk-download or mirror features.
- Do not ingest owner names, personal information or title/deeds information into PropertyDesk.

## Spatial storage decision

The current database has no PostGIS extension installed, but Supabase reports PostGIS 3.3.7 as an available extension and the `extensions` schema exists. The current `pd_provider_records` table is financial-provider shaped. Do not place geometry payloads in that table.

Migration `0010_spatial_features_postgis.sql` prepares a dedicated `pd_spatial_features` table using PostGIS geometry in WGS84, preserves the provider source SRID and provenance, and adds a GiST spatial index. Apply this migration only after reviewing the PR. Feature ingestion remains disabled until dataset-specific reuse permissions and field-level privacy filters are verified. The mobile app should receive simplified geometry or map-service links rather than unbounded raw polygons.

## Acceptance criteria

- Connector rejects malformed JSON, unexpected ArcGIS error payloads, duplicate layer IDs and oversized layer catalogues.
- Only leaf feature layers are exposed as dataset/map resources; group layers are not mistaken for data.
- All requests pass through the existing `SafeHttpClient` and exact host allow-list.
- Discovery does not request feature rows or geometries.
- Resource metadata retains source layer ID, service URL, geometry type, max record count, field names/types, copyright text and discovery timestamp.
- No bulk ingestion is queued as part of discovery.
- Automated tests cover valid services, empty services, ArcGIS error payloads and invalid layer entries.

## Reuse blueprint for other municipalities

Keep service URL, provider name, source ID, allowed host and geographic coverage as configuration. The ArcGIS catalogue parser and future pagination/checkpoint logic should be provider-neutral. For Ugu and the KZN South Coast municipalities, only the source configuration, service URLs, layer classification and permissions should change.

## Source references

- eThekwini cadastral MapServer: https://gis.durban.gov.za/server/rest/services/WebViewers/EXT_Cadastral/MapServer
- External cadastral publisher: https://gis.durban.gov.za/server/rest/services/WebViewers/External_Cadastral_Services_Publisher/MapServer
- eThekwini municipal boundary FeatureServer: https://gis.durban.gov.za/server/rest/services/Hosted/Ethekwini_Municipal_Boundary/FeatureServer
- eThekwini Edge open-data portal: https://edge.durban/
- Official by-laws: https://www.durban.gov.za/page/by-laws
- IDP and SDF documents: https://www.durban.gov.za/page/ethekwini-integrated-development-plan
