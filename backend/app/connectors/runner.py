from dataclasses import dataclass
from typing import Protocol

from app.connectors.http import SafeHttpClient
from app.connectors.models import ConnectorResource
from app.connectors.registry import ConnectorRegistry


class ConnectorRepository(Protocol):
    def source_is_runnable(self, source_id: str) -> bool: ...
    def source_allowed_domains(self, source_id: str) -> set[str]: ...
    def start_run(self, source_id: str) -> str: ...
    def upsert_resource(self, source_id: str, resource: ConnectorResource) -> tuple[str, str]: ...
    def record_version(self, resource_id: str, run_id: str, resource: ConnectorResource) -> bool: ...
    def finish_run(
        self,
        run_id: str,
        *,
        status: str,
        records_seen: int,
        records_created: int,
        records_updated: int,
        records_skipped: int,
        error_summary: str | None = None,
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class ConnectorRunResult:
    source_id: str
    run_id: str
    status: str
    records_seen: int
    records_created: int
    records_updated: int
    records_skipped: int
    versions_created: int


class ConnectorRunFailed(RuntimeError):
    """A connector run failed; internal provider details are intentionally hidden."""


class ConnectorRunner:
    def __init__(
        self,
        registry: ConnectorRegistry,
        repository: ConnectorRepository,
        http_client: SafeHttpClient,
    ) -> None:
        self.registry = registry
        self.repository = repository
        self.http_client = http_client

    def run(self, source_id: str) -> ConnectorRunResult:
        connector = self.registry.get(source_id)
        if not self.repository.source_is_runnable(source_id):
            raise ConnectorRunFailed(
                "Connector source is not approved for retrieval in the PropertyDesk catalogue."
            )

        approved_hosts = self.repository.source_allowed_domains(source_id)
        if not approved_hosts or approved_hosts != self.http_client.allowed_hosts:
            raise ConnectorRunFailed(
                "Connector HTTP host allow-list does not match the approved source catalogue policy."
            )

        run_id = self.repository.start_run(source_id)
        seen = created = updated = skipped = versions = 0

        try:
            resources = connector.discover(self.http_client)
            seen = len(resources)
            processed_ids: set[str] = set()

            for resource in resources:
                if resource.external_id in processed_ids:
                    skipped += 1
                    continue
                processed_ids.add(resource.external_id)
                self.http_client.validate_url(resource.source_url)

                resource_id, persistence_state = self.repository.upsert_resource(
                    source_id, resource
                )
                if persistence_state == "created":
                    created += 1
                elif persistence_state == "updated":
                    updated += 1
                elif persistence_state == "unchanged":
                    skipped += 1
                else:
                    raise RuntimeError("Repository returned an invalid persistence state.")

                if resource.content_hash and self.repository.record_version(
                    resource_id, run_id, resource
                ):
                    versions += 1

            self.repository.finish_run(
                run_id,
                status="succeeded",
                records_seen=seen,
                records_created=created,
                records_updated=updated,
                records_skipped=skipped,
            )
            return ConnectorRunResult(
                source_id=source_id,
                run_id=run_id,
                status="succeeded",
                records_seen=seen,
                records_created=created,
                records_updated=updated,
                records_skipped=skipped,
                versions_created=versions,
            )
        except Exception as exc:
            try:
                self.repository.finish_run(
                    run_id,
                    status="failed",
                    records_seen=seen,
                    records_created=created,
                    records_updated=updated,
                    records_skipped=skipped,
                    error_summary="Connector execution failed.",
                )
            except Exception:
                pass
            raise ConnectorRunFailed("Connector run failed; see the retrieval-run record.") from exc
