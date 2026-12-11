# EDGE Attachment Inspection CLI

The read-only inspector is implemented in `backend/app/edge_attachment_inspect.py`.

## Install optional parsers

From the backend directory:

```bash
python -m pip install -e ".[inspection,dev]"
```

The base application already includes OpenPyXL. The optional `inspection` extra adds PDF and legacy XLS readers.

## Inspect one resource

```bash
python -m app.edge_attachment_inspect --resource-id d8aebd06-6d0d-4aef-8076-e7542691fa1d
```

## Inspect the complete catalogue in batches

```bash
python -m app.edge_attachment_inspect --all --limit 25 --offset 0 --output /tmp/edge-inspection-000.json
```

The `--all` option walks the full catalogue in pages of up to 25 resources. Use a smaller `--limit` if network stability or memory is a concern. The command can take time because it reads the source attachments one at a time.

To inspect a single format:

```bash
python -m app.edge_attachment_inspect --all --format XLSX --limit 25 --output /tmp/edge-xlsx-inspection.json
```

## Safety properties

- Only HTTPS URLs on `datasets.edge.durban` are accepted.
- Redirects are not followed.
- A 50 MB per-attachment response cap is enforced.
- Attachment bytes are held in memory and discarded after inspection.
- ZIP files are listed, not extracted; archive size/member limits are reported.
- The report contains structure, column profiles and privacy-pattern counts, not raw cell values or extracted document text.
- Sensitive-looking headers and values are flagged for manual review.
- The command performs no database writes, no ingestion, and no source-file uploads.
- MP4, QGIS and unknown formats remain link-only/manual-review until a suitable safe inspector is added.
- Inspection is not extraction approval. Review source licence/terms, privacy, relevance and quality before creating an extraction profile.

## Output interpretation

`inspected_structure` means the parser could describe the file structure. It does not mean the content is relevant, safe to ingest, or approved for republication.

`unsupported_dependency` means the optional parser is not installed. `inspection_failed` means the resource could not be safely fetched or parsed; retain its official link and investigate separately.

Use offsets and batch limits to split work. Keep inspection reports separate from source attachments; they contain metadata and structural summaries only.
