# Sprint 12 — eThekwini Environmental GIS Catalogue

## Objective
Add metadata-only discovery for the official eThekwini Environmental Services ArcGIS MapServer.

## Source
- Source ID: `ethekwini-environmental-gis`
- Service: https://gis.durban.gov.za/server/rest/services/WebViewers/Environmental_Services_Publisher/MapServer
- Provider: eThekwini Municipality
- Access: official public ArcGIS REST catalogue
- Discovery: layer and field metadata only

## Scope
The service catalogue lists 17 feature layers, including coastal erosion, coastal zone, rivers, dams, the 100-year flood plain, catchments, quarries, unstable soils, contours and the Metropolitan Open Space System.

## Data handling
- Do not query feature rows or geometries.
- Keep reuse permission unknown and download permission false.
- Public endpoint access is not evidence of redistribution rights.
- Do not present mapped flood/coastal/soil layers as legal determinations or property guarantees.
- Link users to the official service and preserve attribution/licence caveats.
- Reassess any dataset-specific licence or written permission before storing or redistributing data.

## Verification
- Existing cadastral discovery remains registered and unchanged.
- Environmental connector uses the same allow-listed host and SafeHttpClient.
- Run backend connector tests and preview API health check after deployment.
- Register the source in Supabase only after the API deployment is healthy; then run the admin discovery endpoint and verify the layer count.
