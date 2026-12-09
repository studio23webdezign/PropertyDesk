-- Harden trigger and RPC function name resolution against mutable schemas.
-- All application tables and functions referenced by these routines are schema-qualified.
alter function public.propertydesk_set_updated_at()
  set search_path = pg_catalog, public;

alter function public.pd_record_resource_version(uuid, uuid, text, text, timestamptz)
  set search_path = pg_catalog, public;
