import time

import pytest
from conftest import drain, investigated, post, proposal, tick
from pydantic import ValidationError

from backend.api.app.core import db, durable
from backend.api.app.core.settings import Settings, cfg
from backend.api.app.evidence import projection
from backend.worker import worker


def enable(client, monkeypatch):
    # Discover the tenant through an ordinary legacy case in this session.
    path = "cases/" + post(client, "cases").json()["id"]
    legacy = client.get(path).json()
    assert legacy["engine_version"] == "v1"
    monkeypatch.setattr(cfg, "v2_workspace", legacy["tenant"])
    monkeypatch.setattr(cfg, "v2_admissions", True)
    monkeypatch.setattr(cfg, "v2_shadow", False)
    return path


def test_no_unscoped_rollout():
    for workspace in ("", "*", "Aster Bank"):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, v2_admissions=True, v2_workspace=workspace)


def test_case_pinned_across_flags_and_tenants(client, monkeypatch):
    legacy = enable(client, monkeypatch)
    assert post(client, "cases", engine_version="v2").status_code == 422
    key = {"Idempotency-Key": db.uid()}
    opened = client.post("cases", json={}, headers=key).json()
    path = "cases/" + opened["id"]
    assert client.get(path).json()["engine_version"] == "v2"
    client.headers["x-bank"] = "Nila Bank"
    other = "cases/" + post(client, "cases").json()["id"]
    assert client.get(other).json()["engine_version"] == "v1"
    assert client.get(path).status_code == 404
    client.headers["x-bank"] = "Aster Bank"
    monkeypatch.setattr(cfg, "v2_admissions", False)
    assert client.post("cases", json={}, headers=key).json() == opened
    for case in (legacy, path):
        assert post(client, case + "/documents", version=1).status_code == 202
    with monkeypatch.context() as m:
        m.setattr(cfg, "v2_workspace", "")
        drain()
        assert client.get(legacy).json()["version"] > 2
        assert client.get(path).json()["version"] == 2
        assert post(client, path + "/investigations", version=2).status_code == 409
    drain()
    assert client.get(path).json()["version"] > 2


def test_v2_requires_projection_even_when_shadow_off(client, monkeypatch):
    enable(client, monkeypatch)

    def broken(*args):
        raise ValueError("Synthetic divergence")

    monkeypatch.setattr(projection, "project", broken)
    path, r = investigated(client)
    assert r["engine_version"] == "v2" and r["data"]["failed_investigation"]
    with db.engine.connect() as c:
        for table in (db.snapshots, db.ledger, db.operations, db.projections):
            assert not db.fetch(c, table, r["tenant"], r["id"])
    assert client.get(path + "/projection-status").status_code == 409


@pytest.mark.parametrize("phase", ["approve", "admit", "dispatch"])
def test_v2_projection_mismatch_blocks_execution(client, monkeypatch, phase):
    enable(client, monkeypatch)
    path, url, args = proposal(client)
    assert client.get(path + "/projection-status").json()["matched"]
    if phase == "approve":
        monkeypatch.setattr(projection, "compare", lambda *_: False)
        assert post(client, url, decision="approve", **args).status_code == 409
    else:
        post(client, url, decision="approve", **args).raise_for_status()
        if phase == "dispatch":
            assert tick()
        monkeypatch.setattr(projection, "compare", lambda *_: False)
        drain()
    row = client.get(path).json()
    assert row["data"]["actions"][0]["status"] == (
        "pending" if phase == "approve" else "invalidated"
    )
    with db.engine.connect() as c:
        assert not db.fetch(c, db.operations, row["tenant"], row["id"])


def test_v2_dispatch_fenced_and_readback_after_rollback(client, monkeypatch):
    enable(client, monkeypatch)
    path, url, args = proposal(client, fault="timeout")
    post(client, url, decision="approve", **args).raise_for_status()
    assert tick()
    old = worker.next_job()
    assert old.kind == "dispatch" and old.data["engine_version"] == "v2"
    with monkeypatch.context() as m:
        m.setattr(cfg, "v2_workspace", "")
        assert not worker.renew(old, time.time() + 90)
        assert worker.finish(old) == "stale"
    with db.engine.begin() as c:
        stmt = db.jobs.update().filter_by(id=old.id)
        c.execute(stmt.values(until=0, data=dict(old.data, engine_version="v1")))
    assert worker.next_job() is None
    with db.engine.begin() as c:
        c.execute(stmt.values(data=old.data))
    newer = worker.next_job()
    assert newer.id == old.id and newer.tries == old.tries + 1
    assert worker.finish(old) == "stale"
    assert worker.finish(newer) == "done"
    assert worker.finish(newer) == "stale"
    monkeypatch.setattr(cfg, "v2_admissions", False)
    monkeypatch.setattr(cfg, "fee_adjustments", False)
    drain()
    row = client.get(path).json()
    assert row["data"]["actions"][0]["status"] == "verified"
    with db.engine.connect() as c:
        assert len(db.fetch(c, db.operations, row["tenant"], row["id"])) == 1
        assert len(db.fetch(c, db.ledger, row["tenant"], row["id"])) == 2


def test_v2_timer_requires_compatible_owner(client, monkeypatch):
    enable(client, monkeypatch)
    path, row = investigated(client)
    monkeypatch.setattr(durable, "now", lambda: time.time() + 5 * durable.DAY)
    monkeypatch.setattr(cfg, "v2_admissions", False)
    with db.engine.begin() as c:
        with monkeypatch.context() as m:
            m.setattr(cfg, "v2_workspace", "")
            assert not durable.advance(c, row["tenant"])
        assert durable.advance(c, row["tenant"])
    assert client.get(path).json()["data"]["overdue"]
