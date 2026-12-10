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
        for migration in sorted(MIGRATIONS_DIR.glob("000[1-9]_*.sql")):
            conn.execute(migration.read_text(encoding="utf-8"), prepare=False)

    return TEST_DATABASE_URL


@pytest.fixture
def pg(migrated_database):
    with psycopg.connect(migrated_database) as conn:
        try:
            yield conn
        finally:
            conn.rollback()


def seed_source_and_resource(pg, source_id='integration-source'):
    source = pg.execute(
        """
        insert into public.pd_sources
          (source_id, name, category, base_url, access_mode, status, allowed_domains)
        values
          (%s, 'Integration Source', 'geography',
           'https://data.example.gov.za', 'public_web', 'preview',
           array['data.example.gov.za'])
        returning source_id
        """,
        (source_id,),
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
            'pd_geographic_areas', 'pd_resource_geographic_coverage', 'pd_provider_records', 'pd_ingestion_jobs'
          )
        """
    ).fetchall()

    assert len(rows) == 9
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

    reverted_id = pg.execute(
        """
        select public.pd_record_resource_version(%s, %s, %s, %s, null)
        """,
        (resource_id, run_id, first_hash, '"etag-3"'),
    ).fetchone()[0]
    assert reverted_id is not None
    assert reverted_id != first_id

    versions = pg.execute(
        """
        select id, content_hash, is_current
        from public.pd_resource_versions
        where resource_id = %s
        """,
        (resource_id,),
    ).fetchall()
    assert len(versions) == 3
    assert sum(1 for _, content_hash, _ in versions if content_hash == first_hash) == 2
    assert sum(1 for _, content_hash, _ in versions if content_hash == second_hash) == 1
    assert sum(1 for _, _, is_current in versions if is_current) == 1
    assert next(row for row in versions if row[2])[0] == reverted_id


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


def test_catalogue_privileges_are_server_role_only(pg):
    permissions = pg.execute(
        """
        select
          has_table_privilege('anon', 'public.pd_resources', 'select'),
          has_table_privilege('authenticated', 'public.pd_resources', 'select'),
          has_table_privilege('service_role', 'public.pd_resources', 'select'),
          has_function_privilege(
            'anon',
            'public.pd_record_resource_version(uuid, uuid, text, text, timestamp with time zone)',
            'execute'
          ),
          has_function_privilege(
            'authenticated',
            'public.pd_record_resource_version(uuid, uuid, text, text, timestamp with time zone)',
            'execute'
          ),
          has_function_privilege(
            'service_role',
            'public.pd_record_resource_version(uuid, uuid, text, text, timestamp with time zone)',
            'execute'
          )
        """
    ).fetchone()

    assert permissions == (False, False, True, False, False, True)


def test_concurrent_version_writes_leave_exactly_one_current_version(pg):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    _, resource_id = seed_source_and_resource(pg)
    run_ids = [
        pg.execute(
            """
            insert into public.pd_retrieval_runs (source_id, status)
            values ('integration-source', 'running')
            returning id
            """
        ).fetchone()[0]
        for _ in range(2)
    ]
    pg.commit()

    barrier = Barrier(2)

    def write_version(index):
        content_hash = str(index + 1) * 64
        with psycopg.connect(TEST_DATABASE_URL) as connection:
            barrier.wait(timeout=10)
            return connection.execute(
                """
                select public.pd_record_resource_version(%s, %s, %s, null, null)
                """,
                (resource_id, run_ids[index], content_hash),
            ).fetchone()[0]

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(write_version, range(2)))

    assert all(results)
    versions = pg.execute(
        """
        select content_hash, is_current
        from public.pd_resource_versions
        where resource_id = %s
        """,
        (resource_id,),
    ).fetchall()
    assert len(versions) == 2
    assert sum(1 for _, is_current in versions if is_current) == 1
    assert sum(1 for _, is_current in versions if not is_current) == 1


def test_atomic_connector_rpc_persists_resource_and_document_together(pg):
    pg.execute(
        """
        insert into public.pd_sources
          (source_id, name, category, base_url, access_mode, status)
        values
          ('atomic-source', 'Atomic Source', 'geography',
           'https://data.example.gov.za', 'public_web', 'preview')
        """
    )
    resource = {
        "title": "Atomic document",
        "description": "Persisted with its metadata",
        "category": "geography",
        "resource_type": "document",
        "source_url": "https://data.example.gov.za/atomic.pdf",
        "access_classification": "free_online_access",
        "reuse_permission": "unknown",
        "download_permitted": False,
        "metadata": {"provider": "integration"},
    }
    result = pg.execute(
        """
        select * from public.pd_upsert_connector_resource(
          'atomic-source', 'atomic-1', %s::jsonb, true
        )
        """,
        (psycopg.types.json.Jsonb(resource),),
    ).fetchone()

    assert result[1] == "created"
    counts = pg.execute(
        """
        select
          (select count(*) from public.pd_resources where id = %s),
          (select count(*) from public.pd_documents where resource_id = %s)
        """,
        (result[0], result[0]),
    ).fetchone()
    assert counts == (1, 1)


def test_atomic_connector_rpc_rolls_back_resource_when_document_write_fails(pg):
    pg.execute(
        """
        insert into public.pd_sources
          (source_id, name, category, base_url, access_mode, status)
        values
          ('rollback-source', 'Rollback Source', 'geography',
           'https://data.example.gov.za', 'public_web', 'preview')
        """
    )
    pg.execute(
        """
        create function public.fail_document_insert()
        returns trigger language plpgsql as $$
        begin
          raise exception 'forced document insert failure';
        end;
        $$
        """
    )
    pg.execute(
        """
        create trigger fail_document_insert
        before insert on public.pd_documents
        for each row execute function public.fail_document_insert()
        """
    )
    resource = {
        "title": "Must roll back",
        "category": "geography",
        "resource_type": "document",
        "source_url": "https://data.example.gov.za/fail.pdf",
        "access_classification": "free_online_access",
        "reuse_permission": "unknown",
        "download_permitted": False,
        "metadata": {},
    }
    with pytest.raises(psycopg.errors.RaiseException, match="forced document insert failure"):
        with pg.transaction():
            pg.execute(
                """
                select * from public.pd_upsert_connector_resource(
                  'rollback-source', 'rollback-1', %s::jsonb, true
                )
                """,
                (psycopg.types.json.Jsonb(resource),),
            )
    count = pg.execute(
        "select count(*) from public.pd_resources where source_id = 'rollback-source' and external_id = 'rollback-1'"
    ).fetchone()[0]
    assert count == 0


def test_concurrent_atomic_upserts_create_one_resource_and_one_document(pg):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    pg.execute(
        """
        insert into public.pd_sources
          (source_id, name, category, base_url, access_mode, status)
        values
          ('concurrent-upsert-source', 'Concurrent Source', 'geography',
           'https://data.example.gov.za', 'public_web', 'preview')
        """
    )
    pg.commit()
    barrier = Barrier(2)
    resource = {
        "title": "Concurrent document",
        "category": "geography",
        "resource_type": "document",
        "source_url": "https://data.example.gov.za/concurrent.pdf",
        "access_classification": "free_online_access",
        "reuse_permission": "unknown",
        "download_permitted": False,
        "metadata": {},
    }

    def upsert(_):
        with psycopg.connect(TEST_DATABASE_URL) as connection:
            barrier.wait(timeout=10)
            return connection.execute(
                """
                select * from public.pd_upsert_connector_resource(
                  'concurrent-upsert-source', 'same-external-id', %s::jsonb, true
                )
                """,
                (psycopg.types.json.Jsonb(resource),),
            ).fetchone()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(upsert, range(2)))

    assert {row[1] for row in results} == {"created", "unchanged"}
    assert len({row[0] for row in results}) == 1
    counts = pg.execute(
        """
        select
          (select count(*) from public.pd_resources
           where source_id = 'concurrent-upsert-source' and external_id = 'same-external-id'),
          (select count(*) from public.pd_documents
           where document_url = 'https://data.example.gov.za/concurrent.pdf')
        """
    ).fetchone()
    assert counts == (1, 1)



def test_ingestion_job_queue_is_server_only_and_function_search_path_is_pinned(pg):
    table_permissions = pg.execute(
        """
        select relrowsecurity,
          has_table_privilege('anon', 'public.pd_ingestion_jobs', 'select'),
          has_table_privilege('authenticated', 'public.pd_ingestion_jobs', 'select'),
          has_table_privilege('service_role', 'public.pd_ingestion_jobs', 'select')
        from pg_class
        where oid = 'public.pd_ingestion_jobs'::regclass
        """
    ).fetchone()
    assert table_permissions == (True, False, False, True)

    function_permissions = pg.execute(
        """
        select
          has_function_privilege('anon', 'public.pd_claim_ingestion_job(text, integer)', 'execute'),
          has_function_privilege('authenticated', 'public.pd_claim_ingestion_job(text, integer)', 'execute'),
          has_function_privilege('service_role', 'public.pd_claim_ingestion_job(text, integer)', 'execute')
        """
    ).fetchone()
    assert function_permissions == (False, False, True)

    settings = pg.execute(
        """
        select proconfig from pg_proc
        where oid = 'public.pd_claim_ingestion_job(text, integer)'::regprocedure
        """
    ).fetchone()[0]
    assert any(value.startswith("search_path=pg_catalog, public") for value in settings)



def test_ingestion_attempts_ignore_checkpoint_continuations_but_count_retries(pg):
    source, _ = seed_source_and_resource(pg, 'attempt-count-source')
    job_id = pg.execute(
        """
        insert into public.pd_ingestion_jobs (source_id, job_type, status)
        values (%s, 'national_treasury_sync', 'queued')
        returning id
        """,
        (source,),
    ).fetchone()[0]

    first_claim = pg.execute(
        "select attempts from public.pd_claim_ingestion_job('worker-first', 180)"
    ).fetchone()[0]
    assert first_claim == 1

    # A bounded worker run releases its checkpointed job without an error.
    pg.execute(
        """
        update public.pd_ingestion_jobs
        set status = 'queued', locked_by = null, locked_at = null, last_error = null
        where id = %s
        """,
        (job_id,),
    )
    continuation_claim = pg.execute(
        "select attempts from public.pd_claim_ingestion_job('worker-continuation', 180)"
    ).fetchone()[0]
    assert continuation_claim == 1

    # A real failed attempt is released with last_error and consumes a retry.
    pg.execute(
        """
        update public.pd_ingestion_jobs
        set status = 'queued', locked_by = null, locked_at = null,
            last_error = 'database_unavailable'
        where id = %s
        """,
        (job_id,),
    )
    retry_claim = pg.execute(
        "select attempts from public.pd_claim_ingestion_job('worker-retry', 180)"
    ).fetchone()[0]
    assert retry_claim == 2


def test_ingestion_job_claim_reclaims_expired_lease(pg):
    source, _ = seed_source_and_resource(pg, 'lease-reclaim-source')
    job_id = pg.execute(
        """
        insert into public.pd_ingestion_jobs
          (source_id, job_type, status, locked_by, locked_at, attempts)
        values (%s, 'national_treasury_sync', 'running', 'worker-old',
                now() - interval '10 minutes', 1)
        returning id
        """,
        (source,),
    ).fetchone()[0]

    claimed = pg.execute(
        "select id, status, locked_by, attempts from public.pd_claim_ingestion_job('worker-new', 30)"
    ).fetchone()

    assert claimed == (job_id, "running", "worker-new", 2)


def test_concurrent_ingestion_claims_never_return_the_same_job(pg):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    source, _ = seed_source_and_resource(pg, 'concurrent-claim-source')
    for index in range(2):
        pg.execute(
            """
            insert into public.pd_ingestion_jobs (source_id, job_type, status)
            values (%s, 'national_treasury_sync', 'queued')
            """,
            (source,),
        )
    pg.commit()
    barrier = Barrier(2)

    def claim(worker):
        with psycopg.connect(TEST_DATABASE_URL) as connection:
            barrier.wait(timeout=10)
            row = connection.execute(
                "select id from public.pd_claim_ingestion_job(%s, 180)",
                (worker,),
            ).fetchone()
            return row[0] if row else None

    with ThreadPoolExecutor(max_workers=2) as executor:
        claimed = list(executor.map(claim, ["worker-a", "worker-b"]))

    assert all(claimed)
    assert len(set(claimed)) == 2


def test_exhausted_expired_ingestion_job_and_run_are_marked_failed(pg):
    source, _ = seed_source_and_resource(pg, 'exhausted-lease-source')
    run_id = pg.execute(
        """
        insert into public.pd_retrieval_runs (source_id, status)
        values (%s, 'running') returning id
        """,
        (source,),
    ).fetchone()[0]
    job_id = pg.execute(
        """
        insert into public.pd_ingestion_jobs
          (source_id, retrieval_run_id, job_type, status, attempts, max_attempts,
           locked_by, locked_at, checkpoint)
        values (%s, %s, 'national_treasury_sync', 'running', 2, 2,
                'worker-dead', now() - interval '10 minutes',
                '{"records_seen": 900, "records_upserted": 875, "records_created": 875, "records_updated": 0}'::jsonb)
        returning id
        """,
        (source, run_id),
    ).fetchone()[0]

    claimed = pg.execute(
        "select id from public.pd_claim_ingestion_job('worker-next', 30)"
    ).fetchone()
    assert claimed is None

    job = pg.execute(
        "select status, last_error from public.pd_ingestion_jobs where id = %s",
        (job_id,),
    ).fetchone()
    run = pg.execute(
        "select status, records_seen, records_created, error_summary from public.pd_retrieval_runs where id = %s",
        (run_id,),
    ).fetchone()
    assert job == ("failed", "worker_lease_expired_max_attempts")
    assert run[0:3] == ("failed", 900, 875)
    assert "lease expired" in run[3]
