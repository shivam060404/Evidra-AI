import time

import pytest
from conftest import post

from backend.api.app.core.db import engine, jobs, select
from backend.packages.ai_gateway.sarvam import client as gateway
from backend.packages.ai_gateway.schemas.documents import read_source
from backend.worker import worker


@pytest.fixture
def remote(client, monkeypatch):
    monkeypatch.setattr(worker.cfg, "mode", "live")
    operations = {}

    def submit(pdf, keys, *, operation):
        assert engine.pool.checkedout() == 0
        assert operation not in operations
        for name in [
            "sanction",
            "agreement",
            "kfs",
            "insurance",
            "statement",
            "schedule",
        ]:
            source = read_source(pdf, name)
            if source:
                break
        assert set(keys) == set(source[0])
        ref = "provider-" + operation
        operations[operation] = source[0]
        return ref

    def results(ref):
        assert engine.pool.checkedout() == 0
        raw = operations[ref.removeprefix("provider-")]
        return {
            "result": raw,
            "annotations": {
                k: {
                    "confidence": 0.98,
                    "sources": [{"filename": "source.pdf", "page_num": 1}],
                }
                for k in raw
            },
            "usage": {
                "pages_total": 1,
                "pages_processed": 1,
                "pages_succeeded": 1,
                "pages_failed": 0,
            },
        }

    monkeypatch.setattr(gateway, "submit", submit)
    monkeypatch.setattr(gateway, "status", lambda ref: "completed")
    monkeypatch.setattr(gateway, "results", results)
    path = "cases/" + post(client, "cases").json()["id"]
    assert post(client, path + "/documents", version=1).status_code == 202
    return path, operations


def due():
    with engine.begin() as c:
        c.execute(jobs.update().where(jobs.c.status == "pending").values(until=0))


def test_resume_live_stages(remote, client, monkeypatch):
    path, operations = remote
    for _ in range(6):
        assert worker.tick()
    assert len(operations) == 6
    engine.dispose()

    def not_ready(ref):
        assert engine.pool.checkedout() == 0
        return "pending"

    with monkeypatch.context() as m:
        m.setattr(gateway, "status", not_ready)
        due()
        for _ in range(6):
            assert worker.tick()
    due()
    for _ in range(12):
        assert worker.tick()
    result = client.get(path)
    assert "provider-" not in result.text
    assert len(operations) == 6
    assert all(
        d["status"] == "ready" and d["mode"] == "live"
        for d in result.json()["data"]["docs"].values()
    )
    assert result.json()["data"]["docs"]["kfs"]["fields"]["fee"]["value"] == "10000.00"


def test_expired_lease_cannot_overwrite_newer_result(remote, client):
    path, _ = remote
    old = worker.next_job()
    with engine.begin() as c:
        c.execute(jobs.update().where(jobs.c.id == old.id).values(until=-1))
    newer = worker.next_job()
    assert newer.id == old.id and newer.tries > old.tries
    worker.finish(newer, worker.prepare(newer))
    worker.finish(old, failure=ValueError("stale"))
    with engine.connect() as c:
        job = c.execute(select(jobs).where(jobs.c.id == old.id)).mappings().one()
        assert job.data["phase"] == "poll" and job.until > time.time()
    assert "error" not in client.get(path).json()["data"]
    for _ in range(3):
        due()
        for _ in range(20):
            if not worker.tick():
                break


def test_lost_submit_then_investigate(remote, client, monkeypatch):
    """Synthetic provider transport. Exercise real HTTP routes, leases and graph."""
    import httpx
    from conftest import answer, drain

    from backend.packages.agents.investigation import hypotheses

    path, operations = remote
    original_submit = gateway.submit
    first_key = None
    attempts = []

    def lose_response(pdf, keys, *, operation):
        nonlocal first_key
        attempts.append(operation)
        if first_key is None:
            first_key = operation
            original_submit(pdf, keys, operation=operation)
            raise httpx.ReadTimeout("lost response")
        if first_key == operation:
            return "provider-" + operation
        return original_submit(pdf, keys, operation=operation)

    def inspect(context):
        assert engine.pool.checkedout() == 0
        return {
            "hypotheses": context["options"],
            "evidence": context["ids"],
            "next": "authorization",
        }, {}

    monkeypatch.setattr(gateway, "submit", lose_response)
    monkeypatch.setattr(hypotheses, "hypothesize", inspect)
    for _ in range(5):
        due()
        drain()
    assert len(operations) == 6 and attempts.count(first_key) == 2
    r = client.get(path).json()
    assert (
        post(client, path + "/investigations", version=r["version"]).status_code == 202
    )
    drain()
    waiting = client.get(path).json()
    assert waiting["status"] == "AwaitingEvidence"
    review = answer(client, path, waiting)
    assert review["data"]["result"]["review"] == "35000.00"
    assert review["data"]["result"]["residual"] == "0.00"
