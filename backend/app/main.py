from fastapi import FastAPI

from app.connectors.registry import ConnectorRegistry
from app.schemas import HealthResponse, SourceListResponse

API_VERSION = "v1"
SERVICE_NAME = "propertydesk-api"

connector_registry = ConnectorRegistry()

app = FastAPI(
    title="PropertyDesk API",
    description="Unified API for permitted South African property information sources.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)


@app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service=SERVICE_NAME,
        api_version=API_VERSION,
    )


@app.get("/api/v1/sources", response_model=SourceListResponse, tags=["sources"])
def list_sources() -> SourceListResponse:
    items = connector_registry.list_sources()
    return SourceListResponse(items=items, count=len(items))
