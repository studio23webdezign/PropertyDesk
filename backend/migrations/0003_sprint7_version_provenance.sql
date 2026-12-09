-- Link resource versions to the retrieval run that discovered them.
-- Preserve provider validators so connectors can make conditional GET requests.
alter table public.pd_resource_versions
  add column if not exists retrieval_run_id uuid
    references public.pd_retrieval_runs(id) on delete set null,
  add column if not exists source_etag text,
  add column if not exists source_last_modified timestamptz;

create index if not exists pd_resource_versions_retrieval_run_idx
  on public.pd_resource_versions(retrieval_run_id);
