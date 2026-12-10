from app import worker


def test_process_job_persists_page_checkpoint_and_completes(monkeypatch):
    captured = {"upserts": [], "updates": [], "finished": []}

    class FakeHttpClient:
        def __init__(self, allowed_hosts, **kwargs):
            assert allowed_hosts == {worker.API_HOST}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

    class FakeConnector:
        def discover(self, client):
            return []

        def fetch_cube_model(self, client, cube):
            return {"last_updated": "2026-12-08"}

        def fetch_facts_page(self, client, cube, **kwargs):
            assert cube == "municipalities"
            assert kwargs["page"] == 1
            return {
                "data": [{
                    "municipality.demarcation_code": "ETH",
                    "municipality.name": "eThekwini",
                }],
                "total_fact_count": 1,
            }

    class FakeRepository:
        def upsert_resource(self, source_id, resource):
            return ("resource-1", "unchanged")

        def upsert_provider_records(self, source_id, dataset, record_type, records,
                                    run_id, source_url, source_last_updated):
            captured["upserts"].append((dataset, record_type, records, run_id))
            return {"created": len(records), "updated": 0, "upserted": len(records)}

        def finish_run(self, run_id, **kwargs):
            captured["finished"].append((run_id, kwargs))

    class FakeStore:
        def update(self, job_id, worker_id, changes):
            captured["updates"].append((job_id, worker_id, changes))

    monkeypatch.setattr(worker, "SafeHttpClient", FakeHttpClient)
    monkeypatch.setattr(worker, "NationalTreasuryConnector", FakeConnector)
    monkeypatch.setattr(worker, "SupabaseConnectorRepository", FakeRepository)

    worker.process_job(
        {
            "id": "job-1",
            "retrieval_run_id": "run-1",
            "source_id": "national-treasury-municipal-finance",
            "request_payload": {"include_municipalities": True, "datasets": []},
            "checkpoint": {},
        },
        FakeStore(),
        "worker-1",
    )

    assert len(captured["upserts"]) == 1
    assert captured["upserts"][0][0:2] == ("municipalities", "municipality")
    assert captured["finished"][0][1]["status"] == "succeeded"
    assert captured["finished"][0][1]["records_created"] == 1
    assert captured["finished"][0][1]["records_updated"] == 0
    final_update = captured["updates"][-1][2]
    assert final_update["status"] == "succeeded"
    assert final_update["checkpoint"]["datasets_processed"] == ["municipalities"]
    assert final_update["progress"]["records_persisted"] == 1


def test_worker_error_classifier_does_not_expose_exception_messages():
    class SecretFailure(RuntimeError):
        pass

    exc = SecretFailure("sensitive endpoint or credential details")
    assert worker._error_code(exc) == "worker_unexpected_error"


def test_bounded_run_requeues_after_checkpoint_without_marking_job_failed(monkeypatch):
    captured = {"requeued": [], "updates": []}

    class FakeHttpClient:
        def __init__(self, allowed_hosts, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return None

    class FakeConnector:
        def discover(self, client):
            return []
        def fetch_cube_model(self, client, cube):
            return {"last_updated": "2026-12-08"}
        def fetch_facts_page(self, client, cube, **kwargs):
            return {
                "data": [{"municipality.demarcation_code": f"X{i:03d}"} for i in range(500)],
                "total_fact_count": 1000,
            }

    class FakeRepository:
        def upsert_resource(self, source_id, resource):
            return ("resource-1", "unchanged")
        def upsert_provider_records(self, source_id, dataset, record_type, records,
                                    run_id, source_url, source_last_updated):
            return len(records)
        def finish_run(self, run_id, **kwargs):
            raise AssertionError("A partial scheduled batch must not finish the retrieval run.")

    class FakeStore:
        def update(self, job_id, worker_id, changes):
            captured["updates"].append(changes)
        def requeue_checkpointed(self, job_id, worker_id):
            captured["requeued"].append((job_id, worker_id))

    monkeypatch.setattr(worker, "SafeHttpClient", FakeHttpClient)
    monkeypatch.setattr(worker, "NationalTreasuryConnector", FakeConnector)
    monkeypatch.setattr(worker, "SupabaseConnectorRepository", FakeRepository)

    completed = worker.process_job(
        {
            "id": "job-bounded",
            "retrieval_run_id": "run-bounded",
            "source_id": "national-treasury-municipal-finance",
            "request_payload": {"include_municipalities": True, "datasets": []},
            "checkpoint": {},
        },
        FakeStore(),
        "worker-bounded",
        max_pages=1,
    )

    assert completed is False
    assert captured["requeued"] == [("job-bounded", "worker-bounded")]
    assert captured["updates"][0]["checkpoint"]["page"] == 2
    assert captured["updates"][0]["checkpoint"]["records_seen"] == 500
