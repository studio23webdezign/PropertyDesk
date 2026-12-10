-- Link resource versions to the retrieval run that discovered them.
-- Preserve provider validators so connectors can make conditional GET requests.
alter table public.pd_resource_versions
  add column if not exists retrieval_run_id uuid
    references public.pd_retrieval_runs(id) on delete set null,
  add column if not exists source_etag text,
  add column if not exists source_last_modified timestamptz;

create index if not exists pd_resource_versions_retrieval_run_idx
  on public.pd_resource_versions(retrieval_run_id);

-- A content hash may recur after a resource changes and later reverts.
-- Preserve each observed transition as a separate historical version row.
drop index if exists public.pd_resource_versions_hash_unique;

-- Ensure each resource has at most one current version.
create unique index if not exists pd_resource_versions_one_current_idx
  on public.pd_resource_versions(resource_id)
  where is_current;

-- Atomically rotate the current version while serialising concurrent runs on the resource row.
create or replace function public.pd_record_resource_version(
  p_resource_id uuid,
  p_run_id uuid,
  p_content_hash text,
  p_source_etag text default null,
  p_source_last_modified timestamptz default null
)
returns uuid
language plpgsql
security invoker
set search_path = public
as $$
declare
  current_hash text;
  new_version_id uuid;
begin
  if p_content_hash is null or length(p_content_hash) <> 64 then
    raise exception 'A SHA-256 content hash is required';
  end if;

  perform 1 from public.pd_resources where id = p_resource_id for update;
  if not found then
    raise exception 'Resource does not exist';
  end if;

  select content_hash
    into current_hash
    from public.pd_resource_versions
    where resource_id = p_resource_id and is_current = true
    for update;

  if current_hash = p_content_hash then
    return null;
  end if;

  update public.pd_resource_versions
    set is_current = false
    where resource_id = p_resource_id and is_current = true;

  insert into public.pd_resource_versions (
    resource_id,
    retrieval_run_id,
    content_hash,
    source_etag,
    source_last_modified,
    version_label,
    is_current
  ) values (
    p_resource_id,
    p_run_id,
    p_content_hash,
    p_source_etag,
    p_source_last_modified,
    coalesce(p_source_etag, p_content_hash),
    true
  )
  returning id into new_version_id;

  return new_version_id;
end;
$$;

revoke all on function public.pd_record_resource_version(uuid, uuid, text, text, timestamptz)
  from public, anon, authenticated;
grant execute on function public.pd_record_resource_version(uuid, uuid, text, text, timestamptz)
  to service_role;
