from datetime import datetime, timezone

import pytest

from app.connectors.http import SafeHttpClient
from app.connectors.models import ConnectorResource
from app.connectors.registry import ConnectorRegistry
from app.connectors.runner import ConnectorRunFailed, ConnectorRunner
from app.schemas import SourceSummary


class ExampleConnector:
    def __init__(self, resources):
        self.resources = resources

    def describe(self):
        return SourceSummary(
            source_id="example",
            name="Example source",
            category="geography",
            access_mode="public_web",
            status="preview",
            last_checked_at=datetime.now(timezone.utc),
        )

    def discover(self, client):
        return self.resources


class FakeRepository:
    def __init__(self, *, registered=True, persistence_state="created"):
        self.finished = []
        self.versions = 0
        self.registered = registered
        self.persistence_state = persistence_state

    def source_is_runnable(self, source_id):
        return self.registered

    def source_allowed_domains(self, source_id):
        return {"data.example.gov.za"}

    def start_run(self, source_id):
        return "run-1"

    def upsert_resource(self, source_id, resource):
        state = self.persistence_state
        if state == "created" and resource.external_id != "new":
            state = "updated"
        return resource.external_id, state

    def record_version(self, resource_id, run_id, resource):
        self.versions += 1
        return True

    def finish_run(self, run_id, **kwargs):
        self.finished.append((run_id, kwargs))


def resource(external_id="new", content_hash="a" * 64):
    return ConnectorResource(
        external_id=external_id,
        title="Boundary dataset",
        category="geography",
        resource_type="map",
        source_url="https://data.example.gov.za/boundaries",
        access_classification="free_online_access",
        content_hash=content_hash,
    )


def test_runner_records_success_and_deduplicates_provider_ids():
    registry = ConnectorRegistry()
    registry.register(ExampleConnector([resource(), resource(), resource("existing", None)]))
    repository = FakeRepository()

    with SafeHttpClient({"data.example.gov.za"}) as client:
        result = ConnectorRunner(registry, repository, client).run("example")

    assert result.status == "succeeded"
    assert result.records_seen == 3
    assert result.records_created == 1
    assert result.records_updated == 1
    assert result.records_skipped == 1
    assert result.versions_created == 1
    assert repository.finished[0][1]["status"] == "succeeded"


def test_runner_counts_unchanged_resources_as_skipped():
    registry = ConnectorRegistry()
    registry.register(ExampleConnector([resource()]))
    repository = FakeRepository(persistence_state="unchanged")

    with SafeHttpClient({"data.example.gov.za"}) as client:
        result = ConnectorRunner(registry, repository, client).run("example")

    assert result.records_created == 0
    assert result.records_updated == 0
    assert result.records_skipped == 1


def test_runner_refuses_to_start_for_unregistered_source():
    registry = ConnectorRegistry()
    registry.register(ExampleConnector([]))
    repository = FakeRepository(registered=False)

    with SafeHttpClient({"data.example.gov.za"}) as client:
        with pytest.raises(ConnectorRunFailed, match="not approved"):
            ConnectorRunner(registry, repository, client).run("example")

    assert repository.finished == []


def test_runner_marks_run_failed_without_leaking_provider_error():
    class BrokenConnector(ExampleConnector):
        def discover(self, client):
            raise RuntimeError("sensitive provider response")

    registry = ConnectorRegistry()
    registry.register(BrokenConnector([]))
    repository = FakeRepository()

    with SafeHttpClient({"data.example.gov.za"}) as client:
        with pytest.raises(ConnectorRunFailed) as error:
            ConnectorRunner(registry, repository, client).run("example")

    assert "sensitive provider response" not in str(error.value)
    assert repository.finished[0][1]["status"] == "failed"
    assert repository.finished[0][1]["error_summary"] == "Connector execution failed."


def test_runner_rejects_http_client_hosts_outside_source_policy():
    registry = ConnectorRegistry()
    registry.register(ExampleConnector([]))
    repository = FakeRepository()

    with SafeHttpClient({"data.example.gov.za", "unrelated.example.org"}) as client:
        with pytest.raises(ConnectorRunFailed, match="allow-list"):
            ConnectorRunner(registry, repository, client).run("example")

    assert repository.finished == []
