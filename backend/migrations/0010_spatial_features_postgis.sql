-- Dedicated spatial storage for public municipal GIS features.
-- The existing pd_provider_records table remains financial-provider shaped.
-- Geometry is stored in WGS84; source_srid preserves the provider's source CRS.

create extension if not exists postgis with schema extensions;

create table public.pd_spatial_features (
  id uuid primary key default gen_random_uuid(),
  source_id text not null references public.pd_sources(source_id) on update cascade on delete restrict,
  external_layer_id text not null,
  feature_key text not null,
  source_feature_id text,
  municipality_code text,
  geom extensions.geometry(Geometry, 4326) not null,
  source_srid integer not null default 4326 check (source_srid > 0),
  attributes jsonb not null default '{}'::jsonb check (jsonb_typeof(attributes) = 'object'),
  source_url text not null,
  source_edit_timestamp timestamptz,
  content_hash text check (
    content_hash is null or content_hash ~ '^[0-9a-fA-F]{64}$'
  ),
  retrieved_at timestamptz not null default timezone('utc', now()),
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now()),
  constraint pd_spatial_features_source_layer_key
    unique (source_id, external_layer_id, feature_key)
);

create index pd_spatial_features_geom_gist
  on public.pd_spatial_features using gist (geom);

create index pd_spatial_features_source_layer
  on public.pd_spatial_features (source_id, external_layer_id);

create index pd_spatial_features_municipality
  on public.pd_spatial_features (municipality_code)
  where municipality_code is not null;

create trigger pd_spatial_features_updated_at
before update on public.pd_spatial_features
for each row execute function public.propertydesk_set_updated_at();

alter table public.pd_spatial_features enable row level security;

grant all privileges on table public.pd_spatial_features to service_role;
revoke all on public.pd_spatial_features from anon, authenticated;
