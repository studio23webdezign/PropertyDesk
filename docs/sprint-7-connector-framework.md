# Sprint 7 — Connector Framework

## Objective

Build the reusable ingestion boundary that lets PropertyDesk add independent official-data providers without exposing credentials, accepting arbitrary URLs, or silently copying material whose reuse rights are unclear.

## Research decision

The Municipal Demarcation Board (MDB) boundary dataset is the first candidate, not yet an enabled connector. The official download endpoint, current dataset identity, terms and commercial reuse permissions must be verified directly before implementation or seeding. A public download does not by itself grant redistribution rights. If reuse remains unclear, PropertyDesk will publish the official source link and metadata only.

### MDB candidate review — 10 December 2026

**Decision: metadata and official links only; do not ingest or redistribute MDB boundary files yet.**

Primary-source and metadata review found:

- The MDB's official website links users to its Spatial Knowledge Hub for municipal and ward information, printable maps, shapefiles and web map applications: https://www.demarcation.org.za/
- The linked hub is https://spatialhub-mdb-sa.opendata.arcgis.com/.
- MDB's ArcGIS metadata for the *MDB Local Municipalities 2018* dataset describes public use but also says users may not sell the data to third parties or appropriate it for commercial use. It permits research, publications and value-added products such as applications, subject to MDB attribution, and says the original dataset must not be changed and passed on as an MDB product: https://www.arcgis.com/sharing/rest/content/items/27bbdd5b041b4ba6b5707dfed5aa3923/info/metadata/metadata.xml?format=default&output=html
- That metadata is for a 2018 dataset and was revised in 2019. It is not proof of the current dataset's terms or freshness.
- MDB's 2025/26 Annual Performance Plan describes publication of updated municipal outer boundaries following the 2023/24 redetermination process and a 2026 ward-delimitation product through the Spatial Knowledge Hub: https://www.demarcation.org.za/wp-content/uploads/2025/04/MDB-Annual-Performance-Plan-2025-26-PrntC.pdf

**Why this is a gate:** The older metadata both permits value-added applications and restricts commercial appropriation. That wording is not sufficiently clear to establish that a commercial PropertyDesk service may ingest, transform, cache or redistribute the current boundary files. The current hub's item-level licence and update date must be checked for the exact dataset, and written MDB clarification should be obtained before any copying or ingestion.

**Permitted interim product behaviour:** Store the MDB as a source-catalogue entry only when its metadata is verified; show the official hub and item links; identify MDB as custodian; record access and licence status as requiring review. Do not download, cache, transform, tile, embed or redistribute the boundary dataset. Do not mark the source `preview` or `active` for ingestion until the rights gate is resolved.

## Current implementation

- Canonical `ConnectorResource` data model with required stable provider ID, title, category, URL, access class and reuse class.
- Shared `SafeHttpClient` that requires exact host allow-list membership.
- HTTPS-only URLs, no embedded credentials, no IP-literal hosts and no non-standard ports.
- Automatic redirects disabled; 3xx responses are rejected (304 is supported for conditional requests).
- Environment proxies are disabled for connector requests.
- Bounded response size and explicit connect/read timeouts.
- Descriptive PropertyDesk User-Agent.
- Unit tests use HTTPX MockTransport; tests do not call real provider websites.

## Security notes

The HTTP client is a first security boundary, not a complete defence against DNS rebinding. Before enabling production ingestion, enforce DNS/IP policy at connection time (or through a controlled egress proxy), revalidate every redirect if a future source explicitly requires redirects, and apply host policy to retries. Never pass user-supplied URLs to the connector client.

## Next tasks

1. Extend the connector protocol with a discovery method returning canonical resources.
2. Add a runner that records `pd_retrieval_runs`, upserts resources idempotently and stores changed versions only.
3. Add conditional request metadata (ETag and Last-Modified) and version-to-run linkage.
4. Obtain written MDB clarification for commercial use, redistribution, caching, transformation and attribution; verify the exact current dataset item and its update date.
5. Implement the MDB connector only if the current item-level terms and written clarification permit the intended use; otherwise retain official links and metadata only.
6. Add integration tests and verify the deployed API after the migration is applied.

## Acceptance criteria

- [x] Canonical connector resource model validates required identity and access/reuse classifications.
- [x] Shared HTTP client rejects unapproved hosts and unsafe URL forms.
- [x] Redirects are not followed; 304 responses are represented without downloading a body.
- [x] Response-size limits and explicit timeouts are applied.
- [x] Security tests run without live network calls.
- [x] Connector discovery protocol and runner are implemented.
- [x] Retrieval runs and version history are persisted idempotently.
- [ ] Current MDB endpoint, dataset freshness and item-level reuse terms are verified for commercial PropertyDesk use.
- [ ] Written MDB clarification resolves commercial use, caching, transformation and redistribution.
- [ ] First provider connector passes tests and appears in the API only after the legal/access gate is passed.

No production connector is considered live until the source is independently verified and a successful retrieval is recorded in the active database.
