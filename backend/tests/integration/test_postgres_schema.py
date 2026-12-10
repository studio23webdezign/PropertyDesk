from pathlib import Path
import os

import psycopg
import pytest


TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"


@pytest.fixture(scope="session")
def migrated_database():
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not configured; PostgreSQL integration suite skipped.")

    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as conn:
        conn.execute(
            """
            do $roles$
            begin
              if not exists (select 1 from pg_roles where rolname = 'anon') then
                create role anon nologin;
              end if;
              if not exists (select 1 from pg_roles where rolname = 'authenticated') then
                create role authenticated nologin;
              end if;
              if not exists (select 1 from pg_roles where rolname = 'service_role') then
                create role service_role nologin bypassrls;
              end if;
            end
            $roles$;
            """
        )
        for migration in sorted(MIGRATIONS_DIR.glob("000[1-4]_*.sql")):
            conn.execute(migration.read_text(encoding="utf-8"), prepare=False)

    return TEST_DATABASE_URL


@pytest.fixture
def pg(migrated_database):
    with psycopg.connect(migrated_database) as conn:
        try:
            yield conn
        finally:
            conn.rollback()


def seed_source_and_resource(pg):
    source = pg.execute(
        """
        insert into public.pd_sources
          (source_id, name, category, base_url, access_mode, status, allowed_domains)
        values
          ('integration-source', 'Integration Source', 'geography',
           'https://data.example.gov.za', 'public_web', 'preview',
           array['data.example.gov.za'])
        returning source_id
        """
    ).fetchone()[0]

    resource = pg.execute(
        """
        insert into public.pd_resources
          (source_id, external_id, title, category, resource_type, source_url,
           access_classification, reuse_permission, download_permitted)
        values
          (%s, 'resource-1', 'Test resource', 'geography', 'document',
           'https://data.example.gov.za/resource',
           'free_online_access', 'unknown', false)
        returning id
        """,
        (source,),
    ).fetchone()[0]
    return source, resource


def test_migrations_create_server_only_rls_tables(pg):
    rows = pg.execute(
        """
        select relname, relrowsecurity
        from pg_class
        where relnamespace = 'public'::regnamespace
          and relname in (
            'pd_sources', 'pd_resources', 'pd_documents',
            'pd_resource_versions', 'pd_retrieval_runs',
            'pd_geographic_areas', 'pd_resource_geographic_coverage'
          )
        """
    ).fetchall()

    assert len(rows) == 7
    assert all(enabled for _, enabled in rows)


def test_document_relationship_supports_multiple_documents_per_resource(pg):
    _, resource_id = seed_source_and_resource(pg)

    for suffix in ("a", "b"):
        pg.execute(
            """
            insert into public.pd_documents
              (resource_id, title, document_url, access_classification)
            values (%s, %s, %s, 'free_online_access')
            """,
            (
                resource_id,
                f"Document {suffix}",
                f"https://data.example.gov.za/{suffix}.pdf",
            ),
        )

    count = pg.execute(
        "select count(*) from public.pd_documents where resource_id = %s",
        (resource_id,),
    ).fetchone()[0]
    assert count == 2


def test_updated_at_trigger_overwrites_client_supplied_timestamp(pg):
    pg.execute(
        """
        insert into public.pd_sources
          (source_id, name, category, base_url, access_mode)
        values
          ('trigger-source', 'Before', 'geography',
           'https://data.example.gov.za', 'public_web')
        """
    )
    row = pg.execute(
        """
        update public.pd_sources
        set name = 'After', updated_at = '2000-01-01T00:00:00Z'
        where source_id = 'trigger-source'
        returning updated_at
        """
    ).fetchone()
    assert row[0].year > 2000


def test_version_rpc_creates_and_rotates_current_version(pg):
    _, resource_id = seed_source_and_resource(pg)
    run_id = pg.execute(
        """
        insert into public.pd_retrieval_runs (source_id, status)
        values ('integration-source', 'running')
        returning id
        """
    ).fetchone()[0]

    first_hash = "a" * 64
    second_hash = "b" * 64
    first_id = pg.execute(
        """
        select public.pd_record_resource_version(%s, %s, %s, %s, null)
        """,
        (resource_id, run_id, first_hash, '"etag-1"'),
    ).fetchone()[0]
    assert first_id is not None

    same_hash = pg.execute(
        """
        select public.pd_record_resource_version(%s, %s, %s, null, null)
        """,
        (resource_id, run_id, first_hash),
    ).fetchone()[0]
    assert same_hash is None

    second_id = pg.execute(
        """
        select public.pd_record_resource_version(%s, %s, %s, %s, null)
        """,
        (resource_id, run_id, second_hash, '"etag-2"'),
    ).fetchone()[0]
    assert second_id is not None

    versions = pg.execute(
        """
        select content_hash, is_current
        from public.pd_resource_versions
        where resource_id = %s
        """,
        (resource_id,),
    ).fetchall()
    assert dict(versions) == {first_hash: False, second_hash: True}


def test_migration_pins_function_search_paths(pg):
    settings = pg.execute(
        """
        select p.proname, p.proconfig
        from pg_proc p
        join pg_namespace n on n.oid = p.pronamespace
        where n.nspname = 'public'
          and p.proname in ('propertydesk_set_updated_at', 'pd_record_resource_version')
        """
    ).fetchall()

    assert len(settings) == 2
    for _, config in settings:
        assert config is not None
        assert any(setting.startswith("search_path=pg_catalog, public") for setting in config)



def test_catalogue_constraints_reject_unknown_source_status(pg):
    with pytest.raises(psycopg.errors.CheckViolation):
        pg.execute(
            """
            insert into public.pd_sources
              (source_id, name, category, base_url, access_mode, status)
            values
              ('invalid-status', 'Invalid', 'geography',
               'https://data.example.gov.za', 'public_web', 'unapproved')
            """
        )
