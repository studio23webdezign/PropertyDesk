# Sprint 17 — eThekwini EDGE Attachment Inventory

**Snapshot date:** 11 December 2026  
**Source:** `ethekwini-edge-open-data` in Supabase `pd_resources`  
**Inventory file:** `docs/data/ethekwini-edge-attachment-inventory.csv`  
**Status:** Inventory exported and reconciled; attachment content inspection not yet complete.

## 1. Reconciliation

- Resource records: **206**
- Unique EDGE resource IDs: **206**
- Distinct dataset packages: **24**
- Records with official source URL: **206 / 206**
- Records with download URL in source metadata: **206 / 206**
- Records with a recorded licence ID: **206 / 206**
- Records with missing format metadata: **22**
- Records with `download_permitted = false`: **206**
- Records with `reuse_permission = unknown`: **206**

The last two values are conservative PropertyDesk metadata states. They do not, by themselves, prove that EDGE prohibits temporary inspection or reuse. The catalogue reports `license_id=cc-by` for all 206 records, while the internal permission fields remain unresolved. Verify the official licence/terms and any dataset-specific restrictions before extraction or republication. Do not silently convert unknown permission into approval.

## 2. Format distribution

| Format | Resources |
|---|---:|
| PDF | 128 |
| XLSX | 41 |
| XLS | 9 |
| Unspecified | 22 |
| ZIP | 2 |
| DOCX | 1 |
| KML | 1 |
| MP4 | 1 |
| QGIS | 1 |
| **Total** | **206** |

## 3. Catalogue category distribution

| Category | Resources | Packages |
|---|---:|---:|
| municipal_data | 88 | 9 |
| property | 67 | 5 |
| geography | 35 | 6 |
| infrastructure | 15 | 3 |
| environment | 1 | 1 |
| **Total** | **206** | **24** |

## 4. Inspection priorities

Inspect the following subject families first, irrespective of their current file format:

1. Building plans and rezoning / land-use development activity.
2. Property-market and commercial rental indicators.
3. Municipal infrastructure: water, sanitation and electricity.
4. Transport and traffic activity.
5. Ward-level population, labour, employment and economic indicators.
6. Environmental, flood and open-space information.
7. Planning procedure manuals, technical metadata and municipal policy documents.
8. Other economic reports that contain relevant spatial or property-market indicators.

The inventory includes candidate resources that require heightened review before opening or extracting content:
- COVID-19 relief/beneficiary workbooks;
- UIF claims and other individual claims records;
- valuation-roll extracts containing owner or property identifiers;
- skills, employment and survey resources that may contain individual-level or confidential information;
- GIS archives and spatial files subject to source-specific distribution restrictions.

These should not be ingested as individual-level data. Where useful, only non-identifying aggregates may be considered after inspecting the structure and confirming permission.

## 5. Existing partial inspection evidence

The current monthly building-plan approvals workbook was previously inspected at a structural/sample level:

- Resource ID: `d8aebd06-6d0d-4aef-8076-e7542691fa1d`
- Format: XLSX
- Sheet: `Approvals`
- Data rows after header: 488
- Headers include year, month, region, application/approval counts, building size, value, floor area and building categories.
- The sample row was aggregate monthly/region information, not an individual applicant record.
- No rows from this workbook have been ingested.

This is preliminary inspection only; it does not count as complete content validation of the workbook.

## 6. Inventory status and next work

All 206 records have been exported to the CSV. Inspection state is not inferred from file format or catalogue title.

Next:
1. Reconcile the 22 unspecified-format resources using MIME type, file extension, resource description and official package page.
2. Group the 206 resources into dataset families and identify multi-file package relationships.
3. Inspect attachments temporarily for structure and relevant information; do not retain original attachment bodies in Supabase.
4. Record per-resource inspection findings, privacy/licence decisions and direct source links.
5. Only then approve specific extraction profiles and ingest curated, validated records.

**No attachment contents were ingested as part of this inventory export.**
