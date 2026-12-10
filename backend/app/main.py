import os
import secrets

from fastapi import FastAPI, Header, HTTPException, Query

from app import db
from app.connectors.http import SafeHttpClient, SourceFetchError
from app.connectors.national_treasury import (
    API_HOST,
    API_ROOT,
    MAX_SYNC_RECORDS,
    NationalTreasuryConnector,
)
from app.connectors.registry import ConnectorRegistry
from app.connectors.repository import SupabaseConnectorRepository
from app.db import DatabaseConflict, DatabaseUnavailable
from app.schemas import (
    HealthResponse,
    ProviderRecordListResponse,
    ResourceListResponse,
    ResourceSummary,
    SourceListResponse,
    SourceRegistrationRequest,
    SourceSummary,
    TreasurySyncRequest,
    TreasurySyncResponse,
)

API_VERSION = "v1"
SERVICE_NAME = "propertydesk-api"

# Kept for other connectors; persisted source records are served from Supabase.
connector_registry = ConnectorRegistry()
treasury_connector = NationalTreasuryConnector()

app = FastAPI(
    title="PropertyDesk API",
    description="Unified API for South African property information sources.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)


def _require_admin_token(authorization: str | None) -> None:
    configured_token = os.getenv("PROPERTYDESK_ADMIN_TOKEN", "").strip()
    if len(configured_token) < 32:
        raise HTTPException(
            status_code=503,
            detail="Source administration is not securely configured.",
        )
    supplied_token = ""
    if authorization and authorization.startswith("Bearer "):
        supplied_token = authorization[7:].strip()
    if not supplied_token or not secrets.compare_digest(supplied_token, configured_token):
        raise HTTPException(status_code=401, detail="Invalid administrator credentials.")


@app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(status="ok", service=SERVICE_NAME, api_version=API_VERSION)


@app.get("/api/v1/sources", response_model=SourceListResponse, tags=["sources"])
def list_sources() -> SourceListResponse:
    try:
        rows = db.list_sources()
    except DatabaseUnavailable:
        raise HTTPException(
            status_code=503,
            detail="PropertyDesk data service is temporarily unavailable.",
        )
    items = [SourceSummary.model_validate(row) for row in rows]
    return SourceListResponse(items=items, count=len(items))


@app.post("/api/v1/admin/sources", response_model=SourceSummary, status_code=201, tags=["admin"])
def register_source(
    source: SourceRegistrationRequest,
    authorization: str | None = Header(default=None),
) -> SourceSummary:
    _require_admin_token(authorization)
    try:
        row = db.create_source(source.model_dump())
    except DatabaseConflict:
        raise HTTPException(status_code=409, detail="A source with this identifier already exists.")
    except DatabaseUnavailable:
        raise HTTPException(
            status_code=503,
            detail="PropertyDesk data service is temporarily unavailable.",
        )
    return SourceSummary.model_validate(row)


@app.post(
    "/api/v1/admin/sources/{source_id}/sync",
    response_model=TreasurySyncResponse,
    tags=["admin"],
)
def sync_treasury_source(
    source_id: str,
    request: TreasurySyncRequest,
    authorization: str | None = Header(default=None),
) -> TreasurySyncResponse:
    """Fetch real Treasury catalogue/facts and persist them in Supabase."""
    _require_admin_token(authorization)
    expected_source_id = "national-treasury-municipal-finance"
    if source_id != expected_source_id:
        raise HTTPException(status_code=404, detail="No live sync handler exists for this source.")

    repository = SupabaseConnectorRepository()
    approved_hosts = repository.runnable_source_domains(source_id)
    if approved_hosts != {API_HOST}:
        raise HTTPException(
            status_code=409,
            detail="National Treasury source is not enabled for preview retrieval.",
        )

    try:
        run_id = repository.start_run(source_id)
    except DatabaseUnavailable:
        raise HTTPException(status_code=503, detail="Could not start the data retrieval run.")

    records_seen = records_upserted = 0
    datasets_processed: list[str] = []
    source_last_updated: dict[str, str | None] = {}
    truncated_datasets: list[str] = []
    try:
        with SafeHttpClient({API_HOST}, max_response_bytes=5_000_000) as client:
            # Persist the live dataset catalogue on every sync so new cubes appear automatically.
            catalogue = treasury_connector.discover(client)
            for resource in catalogue:
                repository.upsert_resource(source_id, resource)

            if request.include_municipalities:
                cube = "municipalities"
                model = treasury_connector.fetch_cube_model(client, cube)
                updated = model.get("last_updated")
                source_last_updated[cube] = updated if isinstance(updated, str) else None
                batch: list[dict] = []
                cube_stats: dict = {}
                for record in treasury_connector.iter_facts(
                    client, cube, max_records=MAX_SYNC_RECORDS, stats=cube_stats
                ):
                    records_seen += 1
                    batch.append(record)
                    if len(batch) >= 250:
                        records_upserted += repository.upsert_provider_records(
                            source_id, cube, "municipality", batch, run_id,
                            f"{API_ROOT}/cubes/{cube}/facts", source_last_updated[cube],
                        )
                        batch = []
                if batch:
                    records_upserted += repository.upsert_provider_records(
                        source_id, cube, "municipality", batch, run_id,
                        f"{API_ROOT}/cubes/{cube}/facts", source_last_updated[cube],
                    )
                datasets_processed.append(cube)
                if cube_stats.get("truncated"):
                    truncated_datasets.append(cube)

            if request.datasets:
                existing, _ = db.list_provider_records(
                    dataset="municipalities",
                    record_type="municipality",
                    municipality_code=request.municipality_code,
                    limit=1,
                )
                if not existing:
                    raise HTTPException(
                        status_code=404,
                        detail="Municipality code was not found in the live Treasury municipality catalogue.",
                    )

            for cube in request.datasets:
                model = treasury_connector.fetch_cube_model(client, cube)
                updated = model.get("last_updated")
                source_last_updated[cube] = updated if isinstance(updated, str) else None
                batch = []
                cube_stats: dict = {}
                record_type = "audit_opinion" if cube == "audit_opinions" else "financial_fact"
                for record in treasury_connector.iter_facts(
                    client,
                    cube,
                    municipality_code=request.municipality_code,
                    financial_year=request.financial_year,
                    max_records=MAX_SYNC_RECORDS,
                    stats=cube_stats,
                ):
                    records_seen += 1
                    batch.append(record)
                    if len(batch) >= 250:
                        records_upserted += repository.upsert_provider_records(
                            source_id, cube, record_type, batch, run_id,
                            f"{API_ROOT}/cubes/{cube}/facts", source_last_updated[cube],
                        )
                        batch = []
                if batch:
                    records_upserted += repository.upsert_provider_records(
                        source_id, cube, record_type, batch, run_id,
                        f"{API_ROOT}/cubes/{cube}/facts", source_last_updated[cube],
                    )
                datasets_processed.append(cube)
                if cube_stats.get("truncated"):
                    truncated_datasets.append(cube)

        run_status = "partial" if truncated_datasets else "succeeded"
        repository.finish_run(
            run_id,
            status=run_status,
            records_seen=records_seen,
            records_created=records_upserted,
            records_updated=0,
            records_skipped=0,
        )
        return TreasurySyncResponse(
            source_id=source_id,
            run_id=run_id,
            status=run_status,
            datasets_processed=datasets_processed,
            truncated_datasets=truncated_datasets,
            records_seen=records_seen,
            records_upserted=records_upserted,
            municipality_code=request.municipality_code,
            source_last_updated=source_last_updated,
        )
    except HTTPException:
        repository.finish_run(
            run_id, status="failed", records_seen=records_seen,
            records_created=records_upserted, records_updated=0,
            records_skipped=0, error_summary="Treasury retrieval was not completed.",
        )
        raise
    except (SourceFetchError, DatabaseUnavailable, ValueError, RuntimeError):
        repository.finish_run(
            run_id, status="failed", records_seen=records_seen,
            records_created=records_upserted, records_updated=0,
            records_skipped=0, error_summary="Treasury retrieval was not completed.",
        )
        raise HTTPException(
            status_code=502,
            detail="National Treasury retrieval failed. Check the retrieval run and try again.",
        )


@app.get("/api/v1/municipalities", response_model=ProviderRecordListResponse, tags=["municipalities"])
def list_municipalities(
    q: str | None = Query(default=None, max_length=120),
    province: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ProviderRecordListResponse:
    try:
        rows, count = db.list_provider_records(
            dataset="municipalities",
            record_type="municipality",
            province_name=province,
            query=q,
            limit=limit,
            offset=offset,
        )
    except DatabaseUnavailable:
        raise HTTPException(status_code=503, detail="PropertyDesk data service is temporarily unavailable.")
    return ProviderRecordListResponse(items=rows, count=count, limit=limit, offset=offset)


@app.get(
    "/api/v1/municipalities/{municipality_code}/finance",
    response_model=ProviderRecordListResponse,
    tags=["municipalities"],
)
def get_municipality_finance(
    municipality_code: str,
    dataset: str | None = Query(default=None, max_length=40),
    financial_year: int | None = Query(default=None, ge=2000, le=2100),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> ProviderRecordListResponse:
    if not municipality_code.isalnum() or not 2 <= len(municipality_code) <= 8:
        raise HTTPException(status_code=422, detail="Invalid municipality code.")
    allowed_datasets = {
        "incexp_v2", "capital_v2", "financial_position_v2", "repmaint_v2",
        "grants_v2", "audit_opinions", "uifwexp",
    }
    if dataset and dataset not in allowed_datasets:
        raise HTTPException(status_code=422, detail="Unsupported Treasury dataset.")
    try:
        rows, count = db.list_provider_records(
            dataset=dataset,
            municipality_code=municipality_code.upper(),
            financial_year=financial_year,
            limit=limit,
            offset=offset,
        )
    except DatabaseUnavailable:
        raise HTTPException(status_code=503, detail="PropertyDesk data service is temporarily unavailable.")
    return ProviderRecordListResponse(items=rows, count=count, limit=limit, offset=offset)


@app.get("/api/v1/resources", response_model=ResourceListResponse, tags=["resources"])
def search_resources(
    q: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ResourceListResponse:
    try:
        rows, count = db.search_resources(q, category, limit, offset)
    except DatabaseUnavailable:
        raise HTTPException(
            status_code=503,
            detail="PropertyDesk data service is temporarily unavailable.",
        )
    items = [ResourceSummary.model_validate(row) for row in rows]
    return ResourceListResponse(items=items, count=count, limit=limit, offset=offset)
