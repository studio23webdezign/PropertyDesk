import os
import secrets
from dataclasses import asdict

from fastapi import FastAPI, Header, HTTPException, Query

from app import db
from app.connectors.durban_edge import DurbanEdgeCKANConnector
from app.connectors.ethekwini_planning_documents import EThekwiniPlanningDocumentsConnector
from app.connectors.ethekwini_fews_links import EThekwiniFewsLinksConnector
from app.connectors.ethekwini_gis import (
    ArcGISMapServerConnector,
    ETHEKWINI_ENVIRONMENTAL_MAPSERVER,
    ETHEKWINI_GIS_HOST,
)
from app.connectors.http import SafeHttpClient
from app.connectors.national_treasury import API_HOST
from app.connectors.runner import ConnectorRunFailed, ConnectorRunner
from app.connectors.registry import ConnectorRegistry
from app.connectors.repository import SupabaseConnectorRepository
from app.db import DatabaseConflict, DatabaseUnavailable
from app.ingestion_jobs import IngestionJobStore
from app.schemas import (
    HealthResponse,
    ProviderRecordListResponse,
    ResourceListResponse,
    ResourceSummary,
    SourceListResponse,
    SourceRegistrationRequest,
    SourceSummary,
    TreasurySyncRequest,
    TreasurySyncQueuedResponse,
    IngestionJobStatusResponse,
    ConnectorRunResponse,
)

API_VERSION = "v1"
SERVICE_NAME = "propertydesk-api"

# Kept for other connectors; persisted source records are served from Supabase.
connector_registry = ConnectorRegistry()
connector_registry.register(ArcGISMapServerConnector())
connector_registry.register(DurbanEdgeCKANConnector())
connector_registry.register(EThekwiniPlanningDocumentsConnector())
connector_registry.register(EThekwiniFewsLinksConnector())
connector_registry.register(
    ArcGISMapServerConnector(

connector_registry.register(
    ArcGISMapServerConnector(
        source_id="ethekwini-infrastructure-gis",
        service_url="https://gis.durban.gov.za/server/rest/services/WebViewers/Infrastructural_Services_Publisher/MapServer",
        source_name="eThekwini Municipality — Water, Sanitation, Stormwater and Infrastructure GIS",
    )
)
connector_registry.register(
    ArcGISMapServerConnector(
        source_id="ethekwini-social-services-gis",
        service_url="https://gis.durban.gov.za/server/rest/services/WebViewers/Social_Services_Publisher/MapServer",
        source_name="eThekwini Municipality — Social Facilities and Transport GIS",
    )
)
connector_registry.register(
    ArcGISMapServerConnector(
        source_id="ethekwini-open-spaces-gis",
        service_url="https://gis.durban.gov.za/server/rest/services/WebViewers/Open_Spaces/MapServer",
        source_name="eThekwini Municipality — Open Spaces and Municipal Land GIS",
    )
)
connector_registry.register(
    ArcGISMapServerConnector(
        source_id="ethekwini-roads-gis",
        service_url="https://gis.durban.gov.za/server/rest/services/MapServices/Roads/MapServer",
        source_name="eThekwini Municipality — Roads GIS",
    )
)
connector_registry.register(
    ArcGISMapServerConnector(
        source_id="ethekwini-current-cadastral-gis",
        service_url="https://gis.durban.gov.za/server/rest/services/WebViewers/External_Cadastral_Services_Publisher/MapServer",
        source_name="eThekwini Municipality — Current Cadastral and Planning GIS",
    )
)
        source_id="ethekwini-electricity-gis",
        service_url="https://gis.durban.gov.za/server/rest/services/NERSA_Map_MIL1/MapServer",
        source_name="eThekwini Municipality — Electricity Supply and Energy GIS",
    )
)
connector_registry.register(
    ArcGISMapServerConnector(
        source_id="ethekwini-environmental-gis",
        service_url=ETHEKWINI_ENVIRONMENTAL_MAPSERVER,
        source_name="eThekwini Municipality — Environmental Services GIS",
    )
)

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
    response_model=TreasurySyncQueuedResponse,
    status_code=202,
    tags=["admin"],
)
def sync_treasury_source(
    source_id: str,
    request: TreasurySyncRequest,
    authorization: str | None = Header(default=None),
) -> TreasurySyncQueuedResponse:
    """Queue Treasury retrieval and return immediately; a worker performs the sync."""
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

    if request.datasets:
        try:
            existing, _ = db.list_provider_records(
                dataset="municipalities",
                record_type="municipality",
                municipality_code=request.municipality_code,
                limit=1,
            )
        except DatabaseUnavailable:
            raise HTTPException(status_code=503, detail="Could not validate the municipality code.")
        if not existing:
            raise HTTPException(
                status_code=404,
                detail="Municipality code was not found in the live Treasury municipality catalogue.",
            )

    try:
        run_id = repository.start_run(source_id)
    except DatabaseUnavailable:
        raise HTTPException(status_code=503, detail="Could not start the data retrieval run.")

    try:
        job = IngestionJobStore().enqueue(
            source_id,
            run_id,
            request.model_dump(mode="json"),
        )
    except DatabaseUnavailable:
        repository.finish_run(
            run_id, status="failed", records_seen=0, records_created=0,
            records_updated=0, records_skipped=0,
            error_summary="Ingestion job could not be queued.",
        )
        raise HTTPException(status_code=503, detail="Could not queue the data retrieval job.")

    return TreasurySyncQueuedResponse(
        job_id=str(job["id"]),
        run_id=run_id,
        source_id=source_id,
        status="queued",
        status_url=f"/api/v1/admin/ingestion-jobs/{job['id']}",
    )



@app.post(
    "/api/v1/admin/sources/{source_id}/discover",
    response_model=ConnectorRunResponse,
    tags=["admin"],
)
def discover_source(
    source_id: str,
    authorization: str | None = Header(default=None),
) -> ConnectorRunResponse:
    """Discover and catalogue source resources without downloading feature data."""
    _require_admin_token(authorization)
    try:
        connector_registry.get(source_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="No discovery connector exists for this source.")

    repository = SupabaseConnectorRepository()
    approved_hosts = repository.runnable_source_domains(source_id)
    if approved_hosts != getattr(connector_registry.get(source_id), "allowed_hosts", {ETHEKWINI_GIS_HOST}):
        raise HTTPException(
            status_code=409,
            detail="eThekwini GIS source is not enabled for preview discovery.",
        )

    try:
        with SafeHttpClient(approved_hosts, max_response_bytes=5_000_000) as client:
            result = ConnectorRunner(connector_registry, repository, client).run(source_id)
    except ConnectorRunFailed:
        raise HTTPException(
            status_code=502,
            detail="GIS source discovery failed; inspect the retrieval-run record.",
        )
    return ConnectorRunResponse(**asdict(result))


@app.get(
    "/api/v1/admin/ingestion-jobs/{job_id}",
    response_model=IngestionJobStatusResponse,
    tags=["admin"],
)
def get_ingestion_job(
    job_id: str,
    authorization: str | None = Header(default=None),
) -> IngestionJobStatusResponse:
    """Return a safe progress snapshot for an administrator-owned ingestion job."""
    _require_admin_token(authorization)
    try:
        job = IngestionJobStore().get(job_id)
    except DatabaseUnavailable:
        raise HTTPException(status_code=503, detail="Could not read ingestion job status.")
    if not job:
        raise HTTPException(status_code=404, detail="Ingestion job was not found.")
    return IngestionJobStatusResponse.model_validate(job)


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
