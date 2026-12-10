-- Durable queue for long-running source ingestion.
-- Jobs are claimed with SKIP LOCKED and a lease so abandoned work can be retried.
create table public.pd_ingestion_jobs (
  id uuid primary key default gen_random_uuid(),
  source_id text not null references public.pd_sources(source_id) on update cascade on delete restrict,
  retrieval_run_id uuid references public.pd_retrieval_runs(id) on delete set null,
  job_type text not null,
  request_payload jsonb not null default '{}'::jsonb,
  checkpoint jsonb not null default '{}'::jsonb,
  progress jsonb not null default '{}'::jsonb,
  status text not null default 'queued' check (status in ('queued','running','succeeded','partial','failed','cancelled')),
  attempts integer not null default 0 check (attempts >= 0),
  max_attempts integer not null default 5 check (max_attempts between 1 and 20),
  available_at timestamptz not null default now(),
  locked_by text,
  locked_at timestamptz,
  last_error text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  started_at timestamptz,
  finished_at timestamptz,
  constraint pd_ingestion_jobs_running_lease_check check ((status = 'running' and locked_by is not null and locked_at is not null) or status <> 'running')
);

create index pd_ingestion_jobs_queue_idx on public.pd_ingestion_jobs(status, available_at, created_at) where status in ('queued','running');
create index pd_ingestion_jobs_source_idx on public.pd_ingestion_jobs(source_id, created_at desc);
create index pd_ingestion_jobs_run_idx on public.pd_ingestion_jobs(retrieval_run_id);

create trigger pd_ingestion_jobs_updated_at before update on public.pd_ingestion_jobs for each row execute function public.propertydesk_set_updated_at();

alter table public.pd_ingestion_jobs enable row level security;
revoke all on public.pd_ingestion_jobs from anon, authenticated;
grant all privileges on public.pd_ingestion_jobs to service_role;

create or replace function public.pd_claim_ingestion_job(p_worker_id text, p_lease_seconds integer default 180)
returns setof public.pd_ingestion_jobs
language plpgsql security invoker set search_path = pg_catalog, public
as $$
begin
  -- A worker that died on its final allowed attempt must not leave a job
  -- permanently running. Mark the job and its retrieval run failed.
  update public.pd_retrieval_runs as run
  set status = 'failed',
      finished_at = now(),
      records_seen = coalesce((job.checkpoint ->> 'records_seen')::integer, 0),
      records_created = coalesce((job.checkpoint ->> 'records_upserted')::integer, 0),
      error_summary = 'Ingestion worker lease expired after maximum attempts.'
  from public.pd_ingestion_jobs as job
  where run.id = job.retrieval_run_id
    and job.status = 'running'
    and job.attempts >= job.max_attempts
    and job.locked_at < now() - make_interval(secs => greatest(p_lease_seconds, 30));

  update public.pd_ingestion_jobs
  set status = 'failed',
      finished_at = now(),
      locked_by = null,
      locked_at = null,
      last_error = coalesce(last_error, 'worker_lease_expired_max_attempts')
  where status = 'running'
    and attempts >= max_attempts
    and locked_at < now() - make_interval(secs => greatest(p_lease_seconds, 30));

  return query
  with candidate as (
    select id from public.pd_ingestion_jobs
    where attempts < max_attempts
      and (
        (status = 'queued' and available_at <= now())
        or
        (status = 'running' and locked_at < now() - make_interval(secs => greatest(p_lease_seconds, 30)))
      )
    order by available_at asc, created_at asc
    for update skip locked
    limit 1
  )
  update public.pd_ingestion_jobs as job
  set status = 'running',
      locked_by = p_worker_id,
      locked_at = now(),
      attempts = job.attempts + 1,
      started_at = coalesce(job.started_at, now()),
      last_error = null
  from candidate
  where job.id = candidate.id
  returning job.*;
end;
$$;

revoke all on function public.pd_claim_ingestion_job(text, integer) from public, anon, authenticated;
grant execute on function public.pd_claim_ingestion_job(text, integer) to service_role;
