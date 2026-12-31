from base64 import b64encode

import pytest
from conftest import drain, investigated, post

from backend.api.app.core import budget, db
from backend.api.app.core.settings import cfg
from backend.api.app.documents import staging
from backend.api.app.reports.manifest import restore
from backend.api.app.voice import routes as voice
from backend.packages.integrations import storage
from backend.worker import worker


def test_cursor_scope(client):
    p, row = investigated(client)
    url = p + "/changes"
    data = client.get(url).json()
    assert data["resync"] and data["row"] == row and data["events"]
    assert client.get(url, params={"after": data["cursor"]}).status_code == 204
    client.headers["x-role"] = "borrower"
    borrower = client.get(url, params={"after": data["cursor"]}).json()
    assert borrower["resync"] and "events" not in borrower
    assert "docs" not in borrower["row"]["data"]
    assert "portfolio" not in client.get("workspace/changes").json()
    assert client.get(url, params={"after": "bad"}).json()["resync"]
    d = row["data"]
    assert (
        post(
            client,
            "requests/" + d["question_id"] + "/responses",
            case=row["id"],
            generation=d["generation"],
            text="I did not consent",
            confirmed=True,
            version=row["version"],
            language="en-IN",
        ).status_code
        == 202
    )
    drain()
    client.headers["x-role"] = "analyst"
    new = client.get(url, params={"after": data["cursor"]}).json()
    assert not new["resync"] and len(new["events"]) == 2
    assert min(e["seq"] for e in new["events"]) > data["events"][0]["seq"]
    client.headers["x-bank"] = "Nila Bank"
    assert client.get(url, params={"after": new["cursor"]}).status_code == 404


def test_manifest_and_legacy_roles(client):
    p, row = investigated(client)
    path = p + "/report?version="
    original = client.get(path + str(row["version"])).content
    with db.engine.begin() as c:
        record = c.scalar(db.select(db.reports.c.data).filter_by(cid=row["id"]))
        assert record["manifest"] == 1
        legacy = restore(c, row["tenant"], row["id"], record)
        c.execute(
            db.reports.insert().values(
                tenant=row["tenant"],
                cid=row["id"],
                id=db.uid(),
                version=1000,
                data=legacy,
            )
        )
        from fastapi import HTTPException

        with pytest.raises(HTTPException):
            restore(c, row["tenant"], "another", record)
    assert (
        client.get(path + "1000").content.replace(
            b"/ v1000<", f"/ v{row['version']}<".encode()
        )
        == original
    )
    client.headers["x-role"] = "borrower"
    for version in (row["version"], 1000):
        report = client.get(path + str(version))
        assert (
            report.status_code == 200
            and report.content != original
            and "Reconciliation · INR" not in report.text
            and row["data"]["docs"]["kfs"]["id"] not in report.text
            and "fixture-replay" in report.text
        )


def test_abandoned_upload(client, monkeypatch):
    path = "cases/" + post(client, "cases").json()["id"]
    store = storage.store
    written = []

    def fail(key, body):
        assert db.engine.pool.checkedout() == 0
        store(key, body)
        written.append(key)
        raise OSError()

    with monkeypatch.context() as m:
        m.setattr(storage, "store", fail)
        assert post(client, path + "/documents", version=1).status_code == 503
    assert client.get(path).json()["version"] == 1 and len(written) == 1
    assert post(client, path + "/documents", version=1).status_code == 202
    drain()
    with db.engine.begin() as c:
        assert (
            c.execute(
                db.stages.update()
                .where(db.stages.c.cid == path.split("/")[1])
                .values(expires=0)
            ).rowcount
            == 6
        )
    staging.sweep()
    assert not (storage.local_objects / written[0]).exists()
    for doc in client.get(path).json()["data"]["docs"].values():
        assert store(doc["id"])


def test_version_changes_during_voice(client, monkeypatch):
    p, row = investigated(client)
    data = row["data"]
    with db.engine.begin() as c:
        d = c.scalar(db.select(db.cases.c.data).filter_by(id=row["id"]))
        c.execute(
            db.cases.update().filter_by(id=row["id"]).values(data=dict(d, mode="live"))
        )

    def delayed(*_):
        assert db.engine.pool.checkedout() == 0
        with db.engine.begin() as c:
            c.execute(
                db.cases.update()
                .filter_by(id=row["id"])
                .values(version=row["version"] + 1)
            )
        return "private draft"

    monkeypatch.setattr(cfg, "mode", "live")
    monkeypatch.setattr(voice, "transcribe", delayed)
    client.headers["x-role"] = "borrower"
    res = post(
        client,
        p + "/voice",
        language="en-IN",
        audio=b64encode(b"\x1aE\xdf\xa3sample").decode(),
        consent=True,
        generation=data["generation"],
        request_id=data["question_id"],
    )
    assert res.status_code == 409 and "private draft" not in res.text


def test_tenant_attempt_cap(client, monkeypatch):
    p = "cases/" + post(client, "cases").json()["id"]
    tenant = client.get(p).json()["tenant"]
    monkeypatch.setattr(cfg, "tenant_requests_per_day", 1)
    monkeypatch.setattr(cfg, "live_requests_per_day", None)
    with budget.provider_scope(tenant):
        budget.reserve_provider_request()
        with pytest.raises(budget.ProviderBudgetExhausted):
            budget.reserve_provider_request()
    with db.engine.connect() as c:
        assert (
            c.scalar(db.select(db.tenant_requests.c.reserved).filter_by(tenant=tenant))
            == 1
        )


def test_same_document_recovery(client, monkeypatch):
    p = "cases/" + post(client, "cases").json()["id"]
    post(client, p + "/documents", version=1)
    job = worker.next_job()
    assert worker.prepare(job)["status"] == "ready"
    assert worker.finish(job, failure=TimeoutError()) == "failed"
    drain()
    row = client.get(p).json()
    assert (
        post(client, p + "/documents/retry", version=row["version"]).status_code == 202
    )
    monkeypatch.setattr(worker, "extract", lambda *_: pytest.fail("duplicate parse"))
    drain()
    assert (
        client.get(p).json()["data"]["docs"][job.data["kind_name"]]["status"] == "ready"
    )


def test_stale_upload_must_not_attach(client, monkeypatch):
    p = "cases/" + post(client, "cases").json()["id"]
    cid = p.split("/")[1]
    original = storage.store

    def change_case(key, body):
        assert db.engine.pool.checkedout() == 0
        original(key, body)
        with db.engine.begin() as c:
            c.execute(db.cases.update().filter_by(id=cid).values(version=2))

    monkeypatch.setattr(storage, "store", change_case)
    assert post(client, p + "/documents", version=1).status_code == 409
    with db.engine.begin() as c:
        assert not c.scalar(db.select(db.documents.c.id).filter_by(cid=cid))
        c.execute(db.stages.update().filter_by(cid=cid).values(expires=0))
    staging.sweep()
    with db.engine.connect() as c:
        assert not c.scalar(db.select(db.stages.c.id).filter_by(cid=cid))


def test_mismatched_extraction_contract_recomputes(client, monkeypatch):
    p = "cases/" + post(client, "cases").json()["id"]
    post(client, p + "/documents", version=1)
    j = worker.next_job()
    worker.prepare(j)
    worker.finish(j, failure=TimeoutError())
    drain()
    row = client.get(p).json()
    post(client, p + "/documents/retry", version=row["version"]).raise_for_status()
    original = worker.extract
    attempted = []

    def compute(row, payload):
        attempted.append(payload["doc"])
        return original(row, payload)

    monkeypatch.setattr(worker, "extract", compute)
    monkeypatch.setattr(cfg, "v2_layout", not cfg.v2_layout)
    drain()
    assert attempted == [j.data["doc"]]


def test_global_cap_rolls_back_tenant_reservation(client, monkeypatch):
    p = "cases/" + post(client, "cases").json()["id"]
    tenant = client.get(p).json()["tenant"]
    monkeypatch.setattr(cfg, "live_requests_per_day", 0)
    with budget.provider_scope(tenant), pytest.raises(budget.ProviderBudgetExhausted):
        budget.reserve_provider_request()
    with db.engine.connect() as c:
        assert not c.scalar(
            db.select(db.tenant_requests.c.reserved).filter_by(tenant=tenant)
        )
