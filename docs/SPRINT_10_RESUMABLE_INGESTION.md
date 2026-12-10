# Sprint 10 — Durable, resumable ingestion

## Goal
Replace long-running synchronous ingestion requests with durable jobs. An admin request should enqueue work and return immediately; a worker performs bounded units of work and records progress in Postgres.

## Why
The first large eThekwini retry persisted 153,400 records but the HTTP request ended in a 502 after almost eight minutes. The current endpoint performs catalogue discovery, Treasury pagination and Supabase writes inside one request. Render can terminate the request before the work can report its final state.

## Architecture
1. Admin API validates the source and request, creates a retrieval run and a pd_ingestion_jobs row, then returns immediately.
2. A Render background worker claims one job through pd_claim_ingestion_job, which uses FOR UPDATE SKIP LOCKED.
3. Worker fetches a bounded Treasury page, upserts that page using the existing stable (source_id, dataset, record_key) uniqueness key, then persists the next-page checkpoint.
4. A crash between the upsert and checkpoint may replay one page; the upsert is idempotent, so it must not create duplicate provider records.
5. Worker renews its lease and records progress. An expired lease permits another worker to resume the job.
6. Job and retrieval-run statuses are finalized independently from the original HTTP request.

## Initial job contract
- job_type: national_treasury_sync
- request_payload: validated municipality/dataset/year request
- checkpoint: dataset index, current page, records seen, and source update metadata
- progress: current dataset, page, records persisted and provider totals when available
- statuses: queued, running, succeeded, partial, failed, cancelled
- attempts and lease fields protect against worker crashes and concurrent claims

## Delivery phases
- [x] Sprint 10 branch created from the Sprint 9 pagination-completeness preview branch.
- [x] Durable job table and atomic claim function drafted.
- [ ] API enqueue and job-status endpoints.
- [ ] Page-by-page worker with persisted checkpoints and lease renewal.
- [ ] Retry/backoff and sanitized error classification.
- [ ] Tests for concurrent claims, replay after checkpoint loss, expired leases and completion.
- [ ] CI green.
- [ ] Deploy worker to preview only after confirming the Render worker plan/cost.
- [ ] Re-run the two previously capped eThekwini datasets as separate jobs and verify completeness.

## Safety boundaries
- Existing provider records are retained; no destructive reset or truncation.
- No sample records are written to the application database.
- No production deployment, PR merge or Android app change is part of this sprint.
- Worker secrets remain server-side; never log or return credentials.
