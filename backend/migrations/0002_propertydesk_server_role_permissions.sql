-- Keep all PropertyDesk catalogue tables server-only.
-- Backend access uses the Supabase service_role key held only in server environment variables.
grant all privileges on table
  public.pd_sources,
  public.pd_resources,
  public.pd_documents,
  public.pd_resource_versions,
  public.pd_retrieval_runs,
  public.pd_geographic_areas,
  public.pd_resource_geographic_coverage
to service_role;

revoke all on function public.propertydesk_set_updated_at() from public, anon, authenticated;
