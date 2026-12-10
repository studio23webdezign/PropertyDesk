-- Count actual retry attempts, not successful bounded continuation batches.
-- Initial claims, retries released after an error, and expired-lease reclaims
-- consume an attempt. Checkpointed queued continuations do not.
create or replace function public.pd_claim_ingestion_job(p_worker_id text, p_lease_seconds integer default 180)
returns setof public.pd_ingestion_jobs
language plpgsql security invoker set search_path = pg_catalog, public
as $$
begin
  update public.pd_retrieval_runs as run
  set status = 'failed',
      finished_at = now(),
      records_seen = coalesce((job.checkpoint ->> 'records_seen')::integer, 0),
      records_created = coalesce((job.checkpoint ->> 'records_created')::integer, 0),
      records_updated = coalesce((job.checkpoint ->> 'records_updated')::integer, 0),
      records_skipped = greatest(
        coalesce((job.checkpoint ->> 'records_seen')::integer, 0)
        - coalesce((job.checkpoint ->> 'records_upserted')::integer, 0),
        0
      ),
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
    select id, status, last_error
    from public.pd_ingestion_jobs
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
      attempts = job.attempts + case
        when candidate.status = 'running'
          or candidate.last_error is not null
          or job.attempts = 0
        then 1 else 0
      end,
      started_at = coalesce(job.started_at, now()),
      last_error = null
  from candidate
  where job.id = candidate.id
  returning job.*;
end;
$$;

revoke all on function public.pd_claim_ingestion_job(text, integer) from public, anon, authenticated;
grant execute on function public.pd_claim_ingestion_job(text, integer) to service_role;
