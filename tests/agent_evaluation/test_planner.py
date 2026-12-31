import pytest
from conftest import drain, investigated, post

from backend.api.app.core.settings import cfg
from backend.packages.agents.orchestrator import graph


def respond(client, p, row, text):
    d = row["data"]
    client.headers["x-role"] = "borrower"
    url = f"requests/{d['question_id']}/responses"
    body = {
        "case": row["id"],
        "version": row["version"],
        "generation": d["generation"],
        "confirmed": True,
        "language": "en-IN",
        "text": text,
    }
    assert (
        post(client, url, **dict(body, generation=d["generation"] + 1)).status_code
        == 409
    )
    assert post(client, url, **body).status_code == 202
    drain()
    latest = client.get(p).json()
    assert post(client, url, **dict(body, version=latest["version"])).status_code == 409
    client.headers["x-role"] = "analyst"
    return client.get(p).json()


@pytest.mark.parametrize(
    "reply,step",
    [
        ("I did not agree.", "lender"),
        ("I have the signed authorization.", "authorization_record"),
        ("I am not sure which charge this is.", "explain"),
        ("I received INR 920000", "receipt"),
        ("मैंने सहमति नहीं दी।", "lender"),
    ],
)
def test_material_reply(client, monkeypatch, reply, step):
    monkeypatch.setattr(cfg, "planner_mode", "active")
    p, row = investigated(client)
    after = respond(client, p, row, reply)["data"]
    assert after["plan"]["selected"] == step
    assert after["result"] == row["data"]["result"] and not after["actions"]
    if step == "lender":
        assert after["internal_requests"][-1]["owner"] == "analyst"
    else:
        assert (
            after["generation"] == row["data"]["generation"] + 1
            and after["question"] == step
        )


def test_outage(client, monkeypatch):
    monkeypatch.setattr(cfg, "planner_mode", "active")

    def offline(*args):
        raise TimeoutError("sensitive")

    monkeypatch.setattr(graph, "suggest", offline)
    _, row = investigated(client)
    assert row["data"]["suggestion"]["model"] == "deterministic-fallback"
    assert row["data"]["plan"]["override"] and "sensitive" not in str(row)


@pytest.mark.parametrize(
    "reply,proposed",
    [
        ("I did not agree.", "lender"),
        ("I have the signed authorization.", "authorization_record"),
    ],
)
def test_shadow_no_side_effects(client, monkeypatch, reply, proposed):
    monkeypatch.setattr(cfg, "planner_mode", "shadow")
    p, row = investigated(client)
    d = respond(client, p, row, reply)["data"]
    assert d["plan"]["selected"] == proposed
    assert d["plan"]["baseline"] == "review"
    assert (
        d["next"] == "review"
        and not d.get("internal_requests")
        and not d.get("question")
        and not d["actions"]
    )
    assert d["asked"] == 1 and d["result"] == row["data"]["result"]


@pytest.mark.parametrize("mode", ["shadow", "active"])
def test_receipt_only(client, monkeypatch, tmp_path, mode):
    from backend.api.app.documents import routes
    from datasets.release_cases import write_bundle

    monkeypatch.setattr(cfg, "planner_mode", mode)
    write_bundle(
        tmp_path / "disputed",
        loan="DEMO-MSME-001",
        mismatch=False,
        statement_credit="5,03,800.25",
    )
    monkeypatch.setattr(routes, "root", tmp_path)
    _, row = investigated(client)
    d = row["data"]
    assert d["plan"]["selected"] == "receipt" and d["plan"]["baseline"] == "review"
    assert d["next"] == ("review" if mode == "shadow" else "receipt")
    assert d["result"]["residual"] == "999.75" and not d["actions"]


def test_persistent_request_history(client, monkeypatch):
    from backend.api.app.core import db

    monkeypatch.setattr(cfg, "planner_mode", "active")
    p, row = investigated(client)
    offered = respond(client, p, row, "I have the signed authorization.")
    final = respond(client, p, offered, "I did not agree.")
    assert final["status"] == "Review" and not final["data"]["actions"]
    with db.engine.connect() as c:

        def records(table):
            return (
                c.execute(table.select().where(table.c.cid == row["id"]))
                .mappings()
                .all()
            )

        assert len(records(db.responses)) == len(records(db.interpretations)) == 2
        assert {x.data["intent"] for x in records(db.interpretations)} == {
            "offer",
            "denial",
        }
        assert all("text" not in x.data for x in records(db.interpretations))
        assert len(records(db.plans)) == 3
        assert len(records(db.requests)) == len(records(db.dependencies)) == 4
    client.headers["x-role"] = "borrower"
    assert "plan" not in client.get(p).json()["data"]


def test_model_selection_drives_competing_requests(client, monkeypatch, tmp_path):
    from backend.api.app.documents import routes
    from datasets.release_cases import write_bundle

    monkeypatch.setattr(cfg, "planner_mode", "active")
    write_bundle(tmp_path / "disputed", loan="DEMO-MSME-001", mismatch=True)
    monkeypatch.setattr(routes, "root", tmp_path)
    original = graph.suggest
    monkeypatch.setattr(
        graph, "suggest", lambda *args: {**original(*args), "next": "receipt"}
    )
    p, row = investigated(client)
    assert row["data"]["question"] == "receipt"
    second = respond(client, p, row, "I can share my receipt")
    assert second["data"]["question"] == "terms"
    final = respond(client, p, second, "I cannot find the schedule")
    assert final["status"] == "Review" and not final["data"]["actions"]


def test_voice_generation_guard(monkeypatch):
    from fastapi import HTTPException

    from backend.api.app.voice import routes

    row = {
        "status": "AwaitingEvidence",
        "data": {
            "question": "terms",
            "question_id": "next",
            "generation": 2,
            "mode": "live",
            "messages": [],
        },
    }
    with pytest.raises(HTTPException) as err:
        routes.speech(
            row,
            routes.Voice(
                request_id="previous", generation=1, language="en-IN", consent=True
            ),
            "borrower",
        )
    assert err.value.status_code == 409


def test_reported_difference_blocks_adjustment_after_followup(client, monkeypatch):
    monkeypatch.setattr(cfg, "planner_mode", "active")
    p, row = investigated(client)
    second = respond(client, p, row, "I received 900000")
    after = respond(client, p, second, "I cannot find my receipt")
    assert after["data"]["credit_conflict"]
    assert after["data"]["available_actions"] == ["review_task"]
    assert after["data"]["result"] == row["data"]["result"]
    assert (
        post(
            client, p + "/actions", version=after["version"], kind="adjustment"
        ).status_code
        == 409
    )


@pytest.mark.parametrize(
    "text",
    [
        "I have no signed authorization.",
        "I have not signed an authorization.",
        "मेरे पास सहमति पत्र नहीं है।",
    ],
)
def test_negated_offer_is_not_a_document_offer(text):
    from backend.packages.agents.investigation.planner import interpret

    assert (
        interpret({"question": "authorization", "text": text}, {})["intent"] != "offer"
    )


@pytest.mark.parametrize(
    "text,amount",
    [
        ("I received INR 900000.", "900000.00"),
        ("I received ₹9,00,000.50.", "900000.50"),
        ("I received 900000.001.", None),
        ("I received 900000, yesterday.", "900000.00"),
        ("I received 900000 or 955000.", None),
    ],
)
def test_reported_amount_boundaries(text, amount):
    from backend.packages.agents.investigation.planner import interpret

    assert (
        interpret({"question": "receipt", "text": text}, {})["reported_credit"]
        == amount
    )
