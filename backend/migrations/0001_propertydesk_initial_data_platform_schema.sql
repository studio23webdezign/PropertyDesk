-- PropertyDesk initial data platform schema.
-- All provider data remains server-side; public/authenticated direct table access is denied.
-- API access will be mediated by the backend using server-held credentials.

create extension if not exists pgcrypto;

create or replace function public.propertydesk_set_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = timezone('utc', now());
  return new;
end;
$$;

create table public.pd_sources (
  source_id text primary key,
  name text not null,
  category text not null,
  base_url text not null,
  access_mode text not null check (access_mode in ('official_api','public_download','public_web','authenticated','paid','manual_reference')),
  status text not null default 'planned' check (status in ('planned','preview','active','degraded','disabled')),
  terms_url text,
  attribution_text text,
  allowed_domains text[] not null default '{}',
  minimum_request_interval_seconds integer check (minimum_request_interval_seconds is null or minimum_request_interval_seconds >= 0),
  last_checked_at timestamptz,
  last_verified_at timestamptz,
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now())
);

create table public.pd_resources (
  id uuid primary key default gen_random_uuid(),
  source_id text not null references public.pd_sources(source_id) on update cascade on delete restrict,
  external_id text,
  title text not null,
  description text,
  category text not null,
  resource_type text not null default 'information' check (resource_type in ('document','dataset','service','information','map','contact','legislation')),
  source_url text not null,
  access_classification text not null check (access_classification in ('free_download','free_online_access','paid_service','registration_required','request_from_authority')),
  access_notes text,
  reuse_permission text not null default 'unknown' check (reuse_permission in ('unknown','permitted','attribution_required','restricted','prohibited')),
  download_permitted boolean not null default false,
  verification_status text not null default 'preview' check (verification_status in ('preview','verified','needs_review','unavailable','superseded')),
  retrieved_at timestamptz,
  last_verified_at timestamptz,
  source_published_at timestamptz,
  metadata jsonb not null default '{}'::jsonb,
  search_vector tsvector generated always as (to_tsvector('simple', coalesce(title,'') || ' ' || coalesce(description,'') || ' ' || coalesce(category,''))) stored,
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now()),
  unique (source_id, external_id)
);

create table public.pd_documents (
  id uuid primary key default gen_random_uuid(),
  resource_id uuid not null references public.pd_resources(id) on delete cascade,
  title text not null,
  document_url text not null,
  media_type text,
  access_classification text not null check (access_classification in ('free_download','free_online_access','paid_service','registration_required','request_from_authority')),
  reuse_permission text not null default 'unknown' check (reuse_permission in ('unknown','permitted','attribution_required','restricted','prohibited')),
  download_permitted boolean not null default false,
  file_size_bytes bigint check (file_size_bytes is null or file_size_bytes >= 0),
  checksum_sha256 text,
  source_published_at timestamptz,
  retrieved_at timestamptz,
  last_verified_at timestamptz,
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now())
);

create table public.pd_resource_versions (
  id uuid primary key default gen_random_uuid(),
  resource_id uuid not null references public.pd_resources(id) on delete cascade,
  version_label text,
  content_hash text,
  source_modified_at timestamptz,
  retrieved_at timestamptz not null default timezone('utc', now()),
  metadata jsonb not null default '{}'::jsonb,
  is_current boolean not null default true,
  created_at timestamptz not null default timezone('utc', now())
);
create unique index pd_resource_versions_hash_unique on public.pd_resource_versions(resource_id, content_hash) where content_hash is not null;

create table public.pd_retrieval_runs (
  id uuid primary key default gen_random_uuid(),
  source_id text not null references public.pd_sources(source_id) on update cascade on delete restrict,
  started_at timestamptz not null default timezone('utc', now()),
  finished_at timestamptz,
  status text not null default 'running' check (status in ('running','succeeded','partial','failed','cancelled')),
  records_seen integer not null default 0 check (records_seen >= 0),
  records_created integer not null default 0 check (records_created >= 0),
  records_updated integer not null default 0 check (records_updated >= 0),
  records_skipped integer not null default 0 check (records_skipped >= 0),
  error_summary text,
  metadata jsonb not null default '{}'::jsonb
);

create table public.pd_geographic_areas (
  id uuid primary key default gen_random_uuid(),
  area_level text not null check (area_level in ('country','province','district_municipality','local_municipality','metropolitan_municipality','ward','suburb','place')),
  area_code text,
  name text not null,
  province_name text,
  parent_id uuid references public.pd_geographic_areas(id) on delete set null,
  source_url text,
  retrieved_at timestamptz,
  last_verified_at timestamptz,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now())
);
create unique index pd_geographic_areas_level_code_unique on public.pd_geographic_areas(area_level, area_code) where area_code is not null;

create table public.pd_resource_geographic_coverage (
  resource_id uuid not null references public.pd_resources(id) on delete cascade,
  area_id uuid not null references public.pd_geographic_areas(id) on delete cascade,
  coverage_type text not null default 'applies_to' check (coverage_type in ('applies_to','available_in','located_in','covers')),
  primary key (resource_id, area_id, coverage_type)
);

create index pd_resources_source_id_idx on public.pd_resources(source_id);
create index pd_resources_category_idx on public.pd_resources(category);
create index pd_resources_verification_status_idx on public.pd_resources(verification_status);
create index pd_resources_search_vector_idx on public.pd_resources using gin(search_vector);
create index pd_documents_resource_id_idx on public.pd_documents(resource_id);
create index pd_resource_versions_resource_id_idx on public.pd_resource_versions(resource_id);
create index pd_retrieval_runs_source_started_idx on public.pd_retrieval_runs(source_id, started_at desc);
create index pd_geographic_areas_parent_idx on public.pd_geographic_areas(parent_id);
create index pd_resource_geographic_area_idx on public.pd_resource_geographic_coverage(area_id);

create trigger pd_sources_updated_at before update on public.pd_sources for each row execute function public.propertydesk_set_updated_at();
create trigger pd_resources_updated_at before update on public.pd_resources for each row execute function public.propertydesk_set_updated_at();
create trigger pd_documents_updated_at before update on public.pd_documents for each row execute function public.propertydesk_set_updated_at();
create trigger pd_geographic_areas_updated_at before update on public.pd_geographic_areas for each row execute function public.propertydesk_set_updated_at();

alter table public.pd_sources enable row level security;
alter table public.pd_resources enable row level security;
alter table public.pd_documents enable row level security;
alter table public.pd_resource_versions enable row level security;
alter table public.pd_retrieval_runs enable row level security;
alter table public.pd_geographic_areas enable row level security;
alter table public.pd_resource_geographic_coverage enable row level security;

revoke all on public.pd_sources, public.pd_resources, public.pd_documents, public.pd_resource_versions, public.pd_retrieval_runs, public.pd_geographic_areas, public.pd_resource_geographic_coverage from anon, authenticated;
