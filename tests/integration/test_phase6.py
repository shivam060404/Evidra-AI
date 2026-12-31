import time
from base64 import b64encode

import pytest
from conftest import answer, drain, investigated, post, tick

from backend.api.app.core import durable
from backend.api.app.core.db import deadlines, engine, jobs, select, steps
from backend.api.app.documents import routes
from backend.worker import worker
from datasets.layout_v2 import write_bundle
from tests.integration.test_phase5 import approve, propose


def test_seven_days(client, monkeypatch, tmp_path):
    monkeypatch.setattr(worker.cfg, "planner_mode", "active")
    start = time.time()
    from types import SimpleNamespace

    from backend.api.app.actions import service
    from backend.api.app.approvals import routes as approvals
    from backend.worker.tasks import execute

    day = 0
    for module in (service, approvals, execute):
        monkeypatch.setattr(
            module, "time", SimpleNamespace(time=lambda: start + day * 86400)
        )
    monkeypatch.setattr(durable, "now", lambda: start + 86400 * day)
    p, first = investigated(client)
    r = first["data"]["result"]
    from decimal import Decimal

    assert (
        Decimal(r["fee"]) + Decimal(r["premium"]) == 45000
        and Decimal(r["residual"]) == 0
    )
    from backend.worker import scheduler

    original = scheduler.candidates
    with engine.connect() as c:
        tenant = c.scalar(select(jobs.c.tenant).where(jobs.c.cid == first["id"]))
    monkeypatch.setattr(
        scheduler, "candidates", lambda c: [t for t in original(c) if t == tenant]
    )
    assert r["review"] == "35000.00" and r["credit"] == "955000.00"

    def timers():
        with engine.connect() as c:
            return {
                t.request_id: t
                for t in c.execute(
                    select(deadlines).where(deadlines.c.cid == first["id"])
                ).mappings()
            }

    day = 1
    row = answer(client, p, first)
    lender = next(
        x["question_id"]
        for x in row["data"]["internal_requests"]
        if x["question"] == "lender"
    )
    assert timers()[first["data"]["question_id"]].status == "answered"
    due = timers()[lender].due
    day = 2
    from tests.e2e.test_restart import restart

    restart()
    drain()
    assert timers()[lender].due == due and not row["data"]["actions"]
    assert propose(client, p, "10000").status_code == 200
    day = 3
    folder = tmp_path / "DEMO-MSME-001" / "agreement"
    write_bundle(folder)
    monkeypatch.setattr(routes, "replacement_catalog", tmp_path)
    pdf = b64encode((folder / "agreement.pdf").read_bytes()).decode()
    assert (
        post(
            client,
            p + "/documents/replacement",
            kind="agreement",
            version=client.get(p).json()["version"],
            pdf=pdf,
        ).json()["status"]
        == "queued"
    )
    drain()
    assert (
        post(
            client, p + "/investigations", version=client.get(p).json()["version"]
        ).status_code
        == 202
    )
    drain()
    row = client.get(p).json()
    assert row["data"]["actions"][0]["status"] == "invalidated"
    assert row["data"]["snapshot"] != first["data"]["snapshot"]
    assert any(t.status == "cancelled" for t in timers().values())
    day = 4
    client.headers["x-role"] = "borrower"
    assert (
        post(
            client,
            "requests/" + first["data"]["question_id"] + "/responses",
            case=row["id"],
            generation=first["data"]["generation"],
            version=row["version"],
            language="en-IN",
            text="Late reply",
            confirmed=True,
        ).status_code
        == 409
    )
    client.headers["x-role"] = "analyst"
    assert len(client.get(p).json()["data"]["messages"]) == 1
    assert timers()[lender].due == due
    day = 5
    drain()
    from tests.e2e.test_restart import restart

    restart()
    drain()
    assert timers()[lender].status == "escalated"
    assert (
        len(
            [
                x
                for x in client.get(p).json()["data"]["overdue"]
                if x["request_id"] == lender
            ]
        )
        == 1
    )
    day = 6
    drain()
    assert propose(client, p, "10000", "timeout").status_code == 200
    approve(client, p)
    tick()
    tick()
    assert client.get(p).json()["data"]["actions"][-1]["status"] == "unknown"
    day = 7
    restart()
    drain()
    row = client.get(p).json()
    v = row["data"]["actions"][-1]["verification"]
    assert v["ok"] and v["total"] == "965000.00" and len(v["entries"]) == 2
    assert (
        row["status"] == "Review"
        and client.get("portfolio").json()["review"] == "25000.00"
    )


def test_restart_after_acceptance(client, monkeypatch):
    p = "cases/" + post(client, "cases").json()["id"]
    assert post(client, p + "/documents", version=1).status_code == 202
    claim = worker.next_job()
    result = worker.prepare(claim)
    with engine.begin() as c:
        assert c.scalar(select(steps.c.job).where(steps.c.job == claim.id))
        c.execute(jobs.update().where(jobs.c.id == claim.id).values(until=-1))
    engine.dispose()
    newer = worker.next_job()
    assert not worker.renew(claim, time.time() + 120)
    assert worker.renew(newer, time.time() + 240)
    with monkeypatch.context() as m:
        m.setattr(worker, "extract", lambda *_: pytest.fail("repeated extraction"))
        assert worker.prepare(newer) == result
    assert worker.finish(claim, result) == "stale"
    assert worker.finish(newer, result) == "done"
    drain()


def test_billing_pause(client, monkeypatch, caplog):
    import httpx

    from backend.api.app.core.db import dispatch

    monkeypatch.setattr(worker.cfg, "mode", "live")
    path = "cases/" + post(client, "cases").json()["id"]
    post(client, path + "/documents", version=1)
    calls = []

    def denied(*args):
        calls.append(1)
        httpx.Response(
            402, request=httpx.Request("POST", "https://example.invalid")
        ).raise_for_status()

    monkeypatch.setattr(worker, "extract", denied)
    drain()
    row = client.get(path).json()
    assert len(calls) == 1 and "billing paused" in row["data"]["error"]
    assert "Operator review required" in caplog.text
    with engine.begin() as c:
        c.execute(
            dispatch.update().where(dispatch.c.billing == "paused").values(billing=None)
        )
    monkeypatch.setattr(
        worker, "extract", lambda *_: {"status": "review", "fields": {}}
    )
    assert (
        post(client, path + "/documents/retry", version=row["version"]).status_code
        == 202
    )
    drain()
    assert all(
        v["status"] == "review"
        for v in client.get(path).json()["data"]["docs"].values()
    )


def test_interrupted_paid_call(client, monkeypatch):
    monkeypatch.setattr(worker.cfg, "mode", "live")
    path = "cases/" + post(client, "cases").json()["id"]
    post(client, path + "/documents", version=1)
    claim = worker.next_job()

    def interrupted(*_):
        raise SystemExit

    monkeypatch.setattr(worker, "extract", interrupted)
    with pytest.raises(SystemExit):
        worker.prepare(claim)
    with engine.begin() as c:
        c.execute(jobs.update().where(jobs.c.id == claim.id).values(until=-1))
    assert tick()
    assert "uncertain" in client.get(path).json()["data"]["error"]
    monkeypatch.setattr(
        worker, "extract", lambda *_: {"status": "review", "fields": {}}
    )
    drain()
    assert (
        post(
            client,
            path + "/documents/retry",
            version=client.get(path).json()["version"],
        ).status_code
        == 202
    )
    drain()
    assert all(
        v["status"] == "review"
        for v in client.get(path).json()["data"]["docs"].values()
    )


def test_expired_question(client):
    p, row = investigated(client)
    question = row["data"]["question_id"]
    with engine.begin() as c:
        c.execute(
            deadlines.update()
            .where(deadlines.c.request_id == question)
            .values(wake=0, due=1)
        )
    drain()
    after = client.get(p).json()
    assert after["status"] == "Review" and after["data"]["owner"] == "reviewer"
    assert not after["data"].get("question_id") and not after["data"]["actions"]
    assert not after["data"].get("messages")


def test_tenant_limit(client, monkeypatch):
    monkeypatch.setattr(worker.cfg, "tenant_concurrency", 1)
    path = "cases/" + post(client, "cases").json()["id"]
    post(client, path + "/documents", version=1)
    first = worker.next_job()
    assert worker.next_job() is None
    client.cookies.clear()
    client.post("session").raise_for_status()
    other = "cases/" + post(client, "cases").json()["id"]
    post(client, other + "/documents", version=1)
    second = worker.next_job()
    assert second.tenant != first.tenant
    for j in (first, second):
        assert worker.finish(j, worker.prepare(j)) == "done"
    drain()


def test_checkpoint_scope_and_legacy_resume(client):
    from backend.api.app.core.db import cases
    from backend.packages.agents.orchestrator.checkpoints import restore

    path, row = investigated(client)
    with engine.begin() as c:
        d = c.scalar(select(cases.c.data).where(cases.c.id == row["id"]))
        cp = d["checkpoint"]
        scope = {key: cp[key] for key in ("tenant", "case", "run", "snapshot")}
        assert cp["accepted"] and cp["cursor"] == d["question"]
        for field in (*scope, "serializer_version", "graph_version"):
            with pytest.raises(ValueError, match="Incompatible checkpoint"):
                restore({}, dict(cp, **{field: "incompatible"}), scope)
        d["checkpoint"] = cp["payload"]
        c.execute(cases.update().where(cases.c.id == row["id"]).values(data=d))
    assert answer(client, path, row)["status"] == "Review"


def test_output_after_cutoff_is_not_accepted(client):
    path = "cases/" + post(client, "cases").json()["id"]
    post(client, path + "/documents", version=1)
    claim = worker.next_job()
    with pytest.raises(TimeoutError) as expired:
        worker.prepare(claim, cutoff=time.time() - 1)
    assert worker.finish(claim, failure=expired.value) == "failed"
    with engine.connect() as c:
        assert c.scalar(select(steps.c.job).where(steps.c.job == claim.id)) is None
    drain()
    row = client.get(path).json()
    assert (
        post(client, path + "/documents/retry", version=row["version"]).status_code
        == 202
    )
    drain()
    assert all(
        d["status"] == "ready" for d in client.get(path).json()["data"]["docs"].values()
    )


def test_saved_provider_reference_before_poll(client, monkeypatch):
    from backend.worker.tasks.extract import Pending

    monkeypatch.setattr(worker.cfg, "mode", "live")
    path = "cases/" + post(client, "cases").json()["id"]
    post(client, path + "/documents", version=1)
    old = worker.next_job()
    result = Pending(
        dict(old.data, phase="poll", ref="synthetic-reference", polls=0), 0
    )
    monkeypatch.setattr(worker, "extract", lambda *_: result)
    assert worker.prepare(old) == result
    engine.dispose()
    with engine.begin() as c:
        c.execute(jobs.update().where(jobs.c.id == old.id).values(until=-1))
    new = worker.next_job()
    monkeypatch.setattr(worker, "extract", lambda *_: pytest.fail("resent submission"))
    assert worker.finish(new, worker.prepare(new)) == "pending"
    with engine.connect() as c:
        payload = c.scalar(select(jobs.c.data).where(jobs.c.id == new.id))
        assert payload["phase"] == "poll" and payload["ref"] == "synthetic-reference"
    monkeypatch.setattr(
        worker, "extract", lambda *_: {"status": "review", "fields": {}}
    )
    drain()


def test_revised_disclosure_removes_fee_proposal(client, monkeypatch, tmp_path):
    from datasets.layout_v2 import write_record

    path, first = investigated(client)
    answer(client, path, first)
    assert propose(client, path, "10000").status_code == 200
    folder = tmp_path / "DEMO-MSME-001" / "kfs"
    folder.mkdir(parents=True)
    pdf = folder / "revised.pdf"
    write_record(
        pdf,
        "kfs",
        {
            "loan": "DEMO-MSME-001",
            "currency": "INR",
            "date": "2026-12-01",
            "rate": "11.50%",
            "months": "36",
            "fee": "20,000.00",
            "disclosure": "NONE",
        },
    )
    monkeypatch.setattr(routes, "replacement_catalog", tmp_path)
    assert (
        post(
            client,
            path + "/documents/replacement",
            kind="kfs",
            pdf=b64encode(pdf.read_bytes()).decode(),
            version=client.get(path).json()["version"],
        ).json()["status"]
        == "queued"
    )
    drain()
    assert (
        post(
            client, path + "/investigations", version=client.get(path).json()["version"]
        ).status_code
        == 202
    )
    drain()
    after = client.get(path).json()
    if after["data"].get("question"):
        after = answer(client, path, after)
    assert after["data"]["actions"][0]["status"] == "invalidated"
    assert "fee" not in after["data"]["result"]["findings"]
    assert propose(client, path, "10000").status_code == 409


def test_model_budget_exhaustion_keeps_case_recoverable(client, monkeypatch):
    from conftest import opened

    from backend.api.app.core.budget import ProviderBudgetExhausted
    from backend.packages.agents.orchestrator import graph

    path, row = opened(client)

    def exhausted(*args):
        raise ProviderBudgetExhausted()

    with monkeypatch.context() as m:
        m.setattr(graph, "suggest", exhausted)
        assert (
            post(client, path + "/investigations", version=row["version"]).status_code
            == 202
        )
        drain()
    failed = client.get(path).json()
    assert (
        failed["data"]["failed_investigation"]
        and "Daily Sarvam" in failed["data"]["error"]
    )
    assert "suggestion" not in failed["data"]
    assert (
        post(client, path + "/investigations", version=failed["version"]).status_code
        == 202
    )
    drain()
    assert client.get(path).json()["status"] == "AwaitingEvidence"


def test_process_pulse_and_watchdog(monkeypatch, tmp_path):
    from threading import Event

    from backend.worker import health

    stopped = Event()
    monkeypatch.setattr(health, "PULSE", tmp_path / "pulse")
    monkeypatch.setattr(stopped, "wait", lambda *_: stopped.set())
    health.heartbeat(stopped, [time.monotonic() + 60])
    assert health.worker_ready()

    def exit_worker(code):
        raise SystemExit(code)

    monkeypatch.setattr(health.os, "_exit", exit_worker)
    with pytest.raises(SystemExit) as exit_code:
        health.heartbeat(Event(), [time.monotonic() - 1])
    assert exit_code.value.code == 70
