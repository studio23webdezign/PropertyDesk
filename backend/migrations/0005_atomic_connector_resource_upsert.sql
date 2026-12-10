-- Make connector resource and document persistence one atomic database operation.
-- The resource row lock serialises writers for the same provider identifier.
create or replace function public.pd_upsert_connector_resource(
  p_source_id text,
  p_external_id text,
  p_resource jsonb,
  p_is_document boolean default false
)
returns table(resource_id uuid, persistence_state text)
language plpgsql
security invoker
set search_path = pg_catalog, public
as $$
declare
  v_id uuid;
  v_state text;
  v_existing public.pd_resources%rowtype;
  v_document_id uuid;
  v_changed boolean;
  v_retrieved_at timestamptz := clock_timestamp();
begin
  if p_source_id is null or length(trim(p_source_id)) = 0
     or p_external_id is null or length(trim(p_external_id)) = 0
     or p_resource is null or jsonb_typeof(p_resource) <> 'object' then
    raise exception 'Valid source, external identifier and resource object are required';
  end if;

  -- Fast insert path. ON CONFLICT waits for a concurrent insert to finish.
  insert into public.pd_resources (
    source_id, external_id, title, description, category, resource_type,
    source_url, access_classification, access_notes, reuse_permission,
    download_permitted, retrieved_at, metadata
  ) values (
    p_source_id, p_external_id,
    p_resource->>'title', p_resource->>'description',
    p_resource->>'category', p_resource->>'resource_type',
    p_resource->>'source_url', p_resource->>'access_classification',
    p_resource->>'access_notes',
    coalesce(p_resource->>'reuse_permission', 'unknown'),
    coalesce((p_resource->>'download_permitted')::boolean, false),
    v_retrieved_at, coalesce(p_resource->'metadata', '{}'::jsonb)
  )
  on conflict (source_id, external_id) do nothing
  returning id into v_id;

  if v_id is not null then
    v_state := 'created';
  else
    select * into v_existing
    from public.pd_resources
    where source_id = p_source_id and external_id = p_external_id
    for update;

    if not found then
      raise exception 'Resource upsert conflict could not be resolved';
    end if;

    v_id := v_existing.id;
    v_changed :=
      v_existing.title is distinct from p_resource->>'title'
      or v_existing.description is distinct from p_resource->>'description'
      or v_existing.category is distinct from p_resource->>'category'
      or v_existing.resource_type is distinct from p_resource->>'resource_type'
      or v_existing.source_url is distinct from p_resource->>'source_url'
      or v_existing.access_classification is distinct from p_resource->>'access_classification'
      or v_existing.access_notes is distinct from p_resource->>'access_notes'
      or v_existing.reuse_permission is distinct from coalesce(p_resource->>'reuse_permission', 'unknown')
      or v_existing.download_permitted is distinct from coalesce((p_resource->>'download_permitted')::boolean, false)
      or v_existing.metadata is distinct from coalesce(p_resource->'metadata', '{}'::jsonb);

    update public.pd_resources
    set title = p_resource->>'title',
        description = p_resource->>'description',
        category = p_resource->>'category',
        resource_type = p_resource->>'resource_type',
        source_url = p_resource->>'source_url',
        access_classification = p_resource->>'access_classification',
        access_notes = p_resource->>'access_notes',
        reuse_permission = coalesce(p_resource->>'reuse_permission', 'unknown'),
        download_permitted = coalesce((p_resource->>'download_permitted')::boolean, false),
        metadata = coalesce(p_resource->'metadata', '{}'::jsonb),
        retrieved_at = v_retrieved_at
    where id = v_id;
    v_state := case when v_changed then 'updated' else 'unchanged' end;
  end if;

  if p_is_document then
    select d.id into v_document_id
    from public.pd_documents as d
    where d.resource_id = v_id and d.document_url = p_resource->>'source_url'
    for update;

    if v_document_id is null then
      insert into public.pd_documents (
        resource_id, title, document_url, access_classification,
        reuse_permission, download_permitted, retrieved_at
      ) values (
        v_id, p_resource->>'title', p_resource->>'source_url',
        p_resource->>'access_classification',
        coalesce(p_resource->>'reuse_permission', 'unknown'),
        coalesce((p_resource->>'download_permitted')::boolean, false),
        v_retrieved_at
      );
    else
      update public.pd_documents
      set title = p_resource->>'title',
          access_classification = p_resource->>'access_classification',
          reuse_permission = coalesce(p_resource->>'reuse_permission', 'unknown'),
          download_permitted = coalesce((p_resource->>'download_permitted')::boolean, false),
          retrieved_at = v_retrieved_at
      where id = v_document_id;
    end if;
  end if;

  return query select v_id, v_state;
end;
$$;

revoke all on function public.pd_upsert_connector_resource(text, text, jsonb, boolean)
  from public, anon, authenticated;
grant execute on function public.pd_upsert_connector_resource(text, text, jsonb, boolean)
  to service_role;
