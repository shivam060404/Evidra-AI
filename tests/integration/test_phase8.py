from conftest import answer, drain, investigated, post, proposal, tick

from backend.api.app.core import db
from backend.api.app.core.settings import cfg
from tests.agent_evaluation.test_planner import respond
from tests.integration.test_phase5 import approve, propose


def test_history_and_privacy(client, monkeypatch):
    monkeypatch.setattr(cfg, "planner_mode", "active")
    p, first = investigated(client)
    endpoint = p + "/timeline"
    initial = client.get(endpoint).json()
    assert initial["review"] == "35000.00"
    assert any(
        w["owner"] == "borrower" and w["due"] > 0
        for item in initial["history"]
        for w in item["waits"]
    )
    answer(client, p, first)
    assert propose(client, p, "4000.25", "timeout").status_code == 200
    approve(client, p)
    drain()
    detail = client.get(endpoint).json()
    assert detail["verified"] == "4000.25" and detail["review"] == "30999.75"
    fee = next(
        item for item in detail["history"] if item["issue"] == "fee" and item["current"]
    )
    assert (
        fee["previous"] == fee["sources"] and fee["cause"] == "Borrower reply recorded"
    )
    assert {s["document"] for s in fee["sources"]} == {"statement", "kfs", "agreement"}
    assert client.get("operations").status_code == 403
    assert client.get(endpoint, headers={"x-role": "borrower"}).status_code == 403
    assert client.get(endpoint, headers={"x-bank": "Nila Bank"}).status_code == 404


def test_consent_does_not_move_money(client, monkeypatch):
    monkeypatch.setattr(cfg, "planner_mode", "active")
    for text, expected in [
        ("I agreed.", "authorization_record"),
        ("मैंने सहमति नहीं दी।", "lender"),
    ]:
        p, row = investigated(client)
        d = respond(client, p, row, text)["data"]
        assert d["plan"]["selected"] == expected
        assert d["result"] == row["data"]["result"] and not d["actions"]
        assert client.get("portfolio").json()["verified"] == "0.00"


def test_same_actor_rejected(client, caplog):
    p, path, args = proposal(client)
    row = client.get(p).json()
    with db.engine.begin() as c:
        d = c.scalar(db.select(db.cases.c.data).filter_by(id=row["id"]))
        d["actions"][-1]["proposer"] = c.scalar(
            db.select(db.members.c.id).filter_by(tenant=row["tenant"], role="reviewer")
        )
        c.execute(db.cases.update().filter_by(id=row["id"]).values(data=d))
    assert post(client, path, decision="approve", **args).status_code == 409
    assert "Approval denied" in caplog.text
    assert client.get(p).json()["data"]["actions"][-1]["status"] == "pending"


def test_dispatch_freeze_and_readback(client, monkeypatch):
    p, path, args = proposal(client, fault="timeout")
    assert post(client, path, decision="approve", **args).status_code == 200
    tick()
    tick()
    assert client.get(p).json()["data"]["actions"][-1]["status"] == "unknown"
    monkeypatch.setattr(cfg, "fee_adjustments", False)
    db.engine.dispose()
    drain()
    assert client.get(p).json()["data"]["actions"][-1]["status"] == "verified"
    monkeypatch.setattr(cfg, "fee_adjustments", True)
    assert propose(client, p, "1").status_code == 409
    assert client.get("portfolio").json()["verified"] == "10000.00"


def test_midqueue_light_tenant(client):
    heavy = []
    for _ in range(3):
        p = "cases/" + post(client, "cases").json()["id"]
        post(client, p + "/documents", version=1).raise_for_status()
        heavy.append(p)
    tick()
    client.cookies.clear()
    client.post("session").raise_for_status()
    light = "cases/" + post(client, "cases").json()["id"]
    post(client, light + "/documents", version=1).raise_for_status()
    tick()
    assert (
        sum(
            d["status"] == "ready"
            for d in client.get(light).json()["data"]["docs"].values()
        )
        == 1
    )
    drain()
    for path in [*heavy, light]:
        with db.engine.connect() as c:
            ids = c.scalars(
                db.select(db.steps.c.job).filter_by(cid=path.split("/")[1])
            ).all()
            assert len(set(ids)) == len(ids) == 6
