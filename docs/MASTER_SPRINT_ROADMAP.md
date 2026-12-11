# PropertyDesk Master Sprint Roadmap

**Status:** Replanned 11 December 2026  
**Repository:** `studio23webdezign/PropertyDesk`  
**Scope:** South African property-professional information hub and toolbox

This document supersedes the previous forward sprint sequence. It does not undo completed work, authorise bulk ingestion, or imply that unmerged work has been deployed.

## 1. Product and engineering principles

- National South African coverage, delivered municipality-by-municipality.
- Official public sources first; prefer free resources and direct links.
- No AI, CRM, lead generation, listings marketplace, or marketing automation.
- Native Android application; Kotlin/Jetpack Compose; light theme; Poppins; bottom navigation.
- Backend: Python/FastAPI; Supabase PostgreSQL/PostGIS; Render.
- Offline-first catalogue and locally available tools where practical.
- **Link-first documents:** original PDFs, spreadsheets, ZIPs and other attachments remain at their official source. PropertyDesk stores their metadata and direct official URLs, not entire attachment bodies.
- **Selective extraction:** inspect attachments and extract only validated, relevant, non-identifying property intelligence. Do not ingest every row or column merely because it exists.
- Every extracted record must retain provenance: source, resource/document URL, publication/reference period, extraction time and relevant licence/attribution metadata.
- Use stable source-row identities and idempotent upserts. Process writes in batches of 50 unless a tested reason requires otherwise.
- Respect source licences, distribution agreements, privacy constraints, rate limits and technical access restrictions. Publicly reachable does not automatically mean redistributable.
- No production deployment or bulk ingestion until tests and validation gates pass.

## 2. Completed foundation — Sprints 0–16

The following work is retained as completed history, subject to the deployment and run records in the project:

- Product/design specification and native Android application foundation.
- FastAPI backend, Supabase integration, Render deployment and ingestion framework.
- National Treasury municipal finance ingestion for eThekwini: 217,933 records across six datasets.
- eThekwini GIS source discovery: 140 resource records across infrastructure, social services, open spaces, roads, cadastral and electricity categories; environmental GIS metadata also discovered.
- eThekwini EDGE catalogue discovery: 206 resource records, including 128 PDF, 41 XLSX, 9 XLS and other formats.
- Planning-document source catalogue: 13 official links covering IDP, SDF, land-use schemes, by-laws, budgets and related planning resources.
- FEWS telemetry source links catalogued as link-only.
- Spatial database foundation and source connector framework.
- Existing source metadata and original official download links are retained.

These milestones are foundations, not proof that every underlying dataset has been downloaded, inspected, extracted or made available in the Android app.

## 3. Current work status and hold points

### Sprint 17 — EDGE structured ingestion foundation

A spreadsheet importer exists on branch `sprint-17-edge-structured-ingestion`; its latest recorded test result is 11 passing tests. It currently supports a limited set of XLSX resources and has inspection and explicit-ingest modes.

**Replan:** treat this code as a prototype to extend, not as the final ingestion policy. Its current row-oriented import behaviour must be changed to support selective field extraction, attachment inspection across formats, and stable source-row identities.

**Hold:** do not merge, deploy, or run bulk ingestion from this branch until the revised pipeline and tests satisfy the gates below. No Sprint 17 attachment ingestion has been approved or completed.

## 4. Replanned forward sprints

Sprint numbers continue from the existing project history. Each sprint should be developed on a dedicated branch, tested, reviewed, and merged through a pull request. Deploy only when the sprint explicitly requires it.

### Sprint 17 — Attachment inventory and inspection specification
- Reconcile the complete eThekwini EDGE resource catalogue against the 206 discovered resource records.
- Produce an inventory of all attachment formats, titles, descriptions, source URLs, publication dates, licences and package/category.
- Classify resources by property relevance and risk.
- Define inspection status for every resource: pending, inspected, relevant, link-only, unsupported, restricted, or excluded.
- Do not ingest attachment contents in this sprint.
- Deliverable: machine-readable inventory/report and repeatable inspection workflow.

### Sprint 18 — Multi-format attachment inspection
- Build safe, temporary/in-memory or streamed inspection for supported XLSX, XLS, CSV, PDF, DOCX, JSON and ZIP contents.
- Inspect workbook sheets/headers/sample rows; PDF text/tables/pages; document structure; archive contents.
- Never persist whole source attachments in Supabase or a PropertyDesk bucket under this policy.
- Unknown, encrypted, malformed or unsupported formats remain linked and are marked for manual review.
- Deliverable: inspection summaries with source URL and resource ID, without bulk content ingestion.

### Sprint 19 — Reusable relevance, privacy and licence classification
- Create reusable extraction profiles by dataset family.
- Classify fields as relevant, irrelevant, identifying/personal, sensitive, uncertain or prohibited.
- Exclude direct personal identifiers and individual beneficiary/claimant/owner records from ingestion.
- Treat valuation-roll and applicant-level records cautiously; only use appropriately aggregated, non-identifying information where permitted.
- Record licence, attribution and redistribution constraints per resource.
- Deliverable: reviewed extraction profiles and validation rules.

### Sprint 20 — Curated record model and reliable ingestion engine
- Inspect the live Supabase schema and repository upsert behaviour before modifying either.
- Define canonical structured fields and dataset-family schemas; do not store arbitrary full spreadsheet rows by default.
- Add deterministic record keys based on source resource, sheet/table and stable source identifier or source row identity.
- Preserve source and document provenance on every record.
- Support idempotent upserts, update detection, duplicate prevention, dry-run previews, 50-record batches, resumable runs and clear run accounting.
- Add tests for changed source rows, duplicate reruns, missing values, date/number normalisation, privacy blocks and provenance.
- Deliverable: production-candidate selective ingestion engine; no bulk ingestion until acceptance tests pass.

### Sprint 21 — Building-plan and development-activity intelligence
- Inspect the current monthly building-plan approvals workbook (Jan 2017–Feb 2025) and relevant historical/rezoning resources.
- For aggregate building-plan statistics, select meaningful measures such as approval counts, value, floor area, building category, region and month/year.
- Inspect rezoning files for applicant names, addresses, erf identifiers and other identifying fields before deciding whether safe aggregate extraction is possible.
- Avoid treating aggregate approvals as individual property applications.
- Preserve direct official workbook links.
- Deliverable: validated development-activity records and source-linked catalogue entries.

### Sprint 22 — Property market and commercial-space indicators
- Inspect rentable office-space and office-vacancy workbooks.
- Review ward-level economic/GDP and other market-related aggregates for relevance and quality.
- Normalise dates, periods, geography, units and measures.
- Deliverable: curated rental, vacancy and relevant economic indicator datasets.

### Sprint 23 — Municipal services, infrastructure and accessibility
- Inspect water, sanitation, electricity and traffic/transport attachments.
- Prioritise ward-level or area-level aggregate capacity, coverage, infrastructure stock and traffic counts.
- Review incident/issue logs for personal or precise sensitive details; exclude or aggregate only where demonstrably safe and permitted.
- Keep GIS geometry link-first where distribution terms restrict transfer or republication.
- Deliverable: curated infrastructure and accessibility indicators with official source links.

### Sprint 24 — Planning, environmental and spatial-document intelligence
- Inspect relevant planning documents, environmental reports and other technical attachments.
- Extract only useful structured facts, constraints, dates, thresholds and references; do not reproduce whole documents.
- Link the original official documents and retain page/section references where available.
- Respect GIS distribution agreements and any source-specific restrictions.
- Deliverable: searchable planning/environmental knowledge records and source-linked documents.

### Sprint 25 — eThekwini quality assurance and catalogue integration
- Reconcile discovered, inspected, excluded, link-only and ingested resources.
- Validate record counts, coverage, provenance, update behaviour and source freshness.
- Add backend catalogue/search endpoints and connect the relevant information to Android screens.
- Ensure offline catalogue behaviour and clear source attribution.
- Deliverable: eThekwini information catalogue usable in the app, with known coverage gaps documented.

### Sprint 26 — Ugu and South Coast source blueprint
- Replicate the eThekwini discovery and inspection framework for Ugu District and its local municipalities.
- Initial municipal scope: Umdoni (KZN212), Umzumbe (KZN213), uMuziwabantu (KZN214) and Ray Nkonyeni (KZN216).
- Identify official planning, land-use, finance, infrastructure, environmental, transport and demographic sources.
- Deliverable: verified source inventory and implementation plan; no automatic bulk ingestion.

### Sprint 27 — Ugu and South Coast curated ingestion
- Apply the approved extraction profiles to inspected and permitted resources.
- Ingest validated, relevant, non-identifying records with provenance and stable keys.
- Validate geographic coverage, source quality and record freshness.
- Deliverable: first curated Ugu/South Coast information datasets.

### Sprint 28 — National expansion framework
- Generalise the municipality connector, inventory, inspection, extraction and validation workflows.
- Prioritise additional municipalities based on source availability and property-professional value.
- Deliverable: repeatable national expansion process, not a promise that every municipality already has equivalent data coverage.

## 5. Cross-sprint acceptance gates

A dataset must not be ingested until all applicable checks pass:

1. **Source identity:** known source and resource IDs, official URL, title and geography.
2. **Format inspection:** content structure and representative values inspected; attachment remains at the official source.
3. **Relevance:** each selected field has a documented PropertyDesk use.
4. **Privacy:** no direct personal identifiers or disallowed individual-level records.
5. **Licence and access:** source terms, attribution and redistribution restrictions reviewed.
6. **Quality:** units, geography, dates, nulls, duplicates and obvious anomalies checked.
7. **Provenance:** each record can be traced to its source resource and reference period.
8. **Idempotency:** repeat runs do not create duplicate records; changed source values update the intended record.
9. **Operational safety:** dry-run reviewed, batch size controlled, run resumable, errors observable.
10. **Testing:** automated tests pass and ingestion counts are reconciled before merge/deployment.

A resource can be valuable to PropertyDesk while remaining link-only. Inspection does not imply permission to ingest or republish.

## 6. Required inventory statuses

Use consistent status values in inventory and reporting:

- `pending_inspection`
- `inspected_relevant`
- `inspected_not_relevant`
- `link_only`
- `restricted`
- `privacy_excluded`
- `unsupported_format`
- `inspection_failed`
- `approved_for_extraction`
- `extracted_validated`
- `ingested`

Keep inspection, extraction approval and ingestion as separate states.

## 7. Immediate next actions

1. Start with the current eThekwini EDGE catalogue already registered in Supabase.
2. Export/reconcile its full resource inventory and attachment metadata.
3. Inspect all attachments in manageable batches, recording status and findings.
4. Update Sprint 17 importer design only after the inspection needs are understood.
5. Do not insert the 488 building-plan rows or any other new attachment data until the relevant extraction profile and acceptance gates are approved.
6. Preserve completed finance, GIS, planning and source-discovery work; do not rerun expensive ingestion simply because the roadmap changed.

## 8. Project tracking rule

At the end of each sprint, update this roadmap with:
- branch and pull request;
- commit and deployment references, where applicable;
- tests and their results;
- source/resource IDs covered;
- inspected, approved, excluded and ingested counts;
- known limitations and the next sprint's entry criteria.

**Guiding rule:** inspect broadly, extract selectively, store structured intelligence, and link to original documents.
