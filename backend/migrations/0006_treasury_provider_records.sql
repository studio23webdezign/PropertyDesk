-- Persist real provider records separately from the source/resource catalogue.
-- All reads and writes are mediated by the backend using service_role.
create table public.pd_provider_records (
  id uuid primary key default gen_random_uuid(),
  source_id text not null references public.pd_sources(source_id) on update cascade on delete restrict,
  dataset text not null,
  record_key text not null,
  record_type text not null check (record_type in ('municipality','financial_fact','audit_opinion','other')),
  municipality_code text,
  municipality_name text,
  province_name text,
  municipality_category text,
  financial_year integer,
  financial_period text,
  amount_type_code text,
  item_code text,
  item_label text,
  amount numeric,
  payload jsonb not null,
  source_url text not null,
  source_last_updated text,
  retrieval_run_id uuid references public.pd_retrieval_runs(id) on delete set null,
  retrieved_at timestamptz not null default timezone('utc', now()),
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now()),
  unique (source_id, dataset, record_key)
);

create index pd_provider_records_municipality_idx
  on public.pd_provider_records(municipality_code, dataset, financial_year);
create index pd_provider_records_dataset_type_idx
  on public.pd_provider_records(dataset, record_type);
create index pd_provider_records_province_idx
  on public.pd_provider_records(province_name);
create index pd_provider_records_payload_gin_idx
  on public.pd_provider_records using gin(payload);

create trigger pd_provider_records_updated_at
  before update on public.pd_provider_records
  for each row execute function public.propertydesk_set_updated_at();

alter table public.pd_provider_records enable row level security;
revoke all on public.pd_provider_records from anon, authenticated;
grant all privileges on public.pd_provider_records to service_role;

-- National Treasury is available for preview retrieval. This seed only registers
-- the provider; the first real sync is an explicit admin action.
insert into public.pd_sources (
  source_id, name, category, base_url, access_mode, status, terms_url,
  attribution_text, allowed_domains, minimum_request_interval_seconds
) values (
  'national-treasury-municipal-finance',
  'National Treasury — Municipal Finance Data',
  'municipal_finance',
  'https://municipaldata.treasury.gov.za/api',
  'official_api',
  'preview',
  'https://municipalmoney.gov.za/terms',
  'Source: National Treasury Municipal Finance Data / Municipal Money. Include the dataset reporting period and retrieval date; do not imply National Treasury endorsement.',
  array['municipaldata.treasury.gov.za'],
  2
)
on conflict (source_id) do update set
  name = excluded.name,
  category = excluded.category,
  base_url = excluded.base_url,
  access_mode = excluded.access_mode,
  terms_url = excluded.terms_url,
  attribution_text = excluded.attribution_text,
  allowed_domains = excluded.allowed_domains,
  minimum_request_interval_seconds = excluded.minimum_request_interval_seconds;
