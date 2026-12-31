import shutil

from conftest import answer, drain, investigated, post, tick

from backend.api.app.documents import routes
from datasets.release_cases import write_bundle


def propose(client, p, amount, fault="normal"):
    client.headers["x-role"] = "analyst"
    return post(
        client,
        p + "/proposals",
        version=client.get(p).json()["version"],
        kind="adjustment",
        allocations={"fee": amount},
        currency="INR",
        fault=fault,
    )


def approve(client, p):
    client.headers["x-role"] = "reviewer"
    row = client.get(p).json()
    action = row["data"]["actions"][-1]
    assert (
        post(
            client,
            "approvals/" + action["id"] + "/decisions",
            case=row["id"],
            version=row["version"],
            decision="approve",
            digest=action["digest"],
            reason="Checked fee deduction",
        ).status_code
        == 200
    )


def disposition(client, p, name, outcome, refs=None):
    client.headers["x-role"] = "reviewer"
    row = client.get(p).json()
    d = row["data"]
    return post(
        client,
        f"findings/{name}/dispositions",
        case=row["id"],
        version=row["version"],
        snapshot=d["snapshot"],
        outcome=outcome,
        reason="Reviewed source comparison and repayment terms",
        facts=refs
        if refs is not None
        else next(x["facts"] for x in d["result"]["links"] if x["name"] == name),
    )


def test_split_timeout(client):
    p, row = investigated(client)
    answer(client, p, row)
    assert propose(client, p, "4000.25", "timeout").status_code == 200
    assert propose(client, p, "4000.25").status_code == 409
    approve(client, p)
    tick()
    tick()
    assert propose(client, p, "5999.75").status_code == 409
    drain()
    assert client.get("portfolio").json()["review"] == "30999.75"
    assert propose(client, p, "5999.76").status_code == 409
    assert propose(client, p, "5999.75").status_code == 200
    approve(client, p)
    drain()
    row = client.get(p).json()
    v = row["data"]["actions"][-1]["verification"]
    assert row["status"] == "Review" and v["ok"] and v["total"] == "965000.00"
    assert len(v["entries"]) == 3
    assert propose(client, p, "0.01").status_code == 409
    assert disposition(client, p, "fee", "verified_correction").status_code == 200
    assert disposition(client, p, "insurance", "verified_correction").status_code == 409
    assert disposition(client, p, "insurance", "open_escalation").status_code == 200
    assert (
        post(
            client,
            p + "/closure",
            version=client.get(p).json()["version"],
            reason="Reviewer confirmed",
        ).status_code
        == 409
    )


def test_schedule_disposition(client, tmp_path, monkeypatch):
    for name, mismatch in (("disputed", False), ("other", True)):
        write_bundle(tmp_path / name, mismatch=mismatch, loan="DEMO-MSME-001")
    shutil.copyfile(tmp_path / "other/schedule.pdf", tmp_path / "disputed/schedule.pdf")
    monkeypatch.setattr(routes, "root", tmp_path)
    p, row = investigated(client)
    if row["data"].get("question"):
        from tests.agent_evaluation.test_planner import respond

        respond(client, p, row, "I cannot provide a newer repayment schedule.")
    assert (
        disposition(
            client, p, "schedule", "supported_no_action", ["foreign"]
        ).status_code
        == 409
    )
    assert disposition(client, p, "schedule", "supported_no_action").status_code == 200
    assert (
        post(
            client,
            p + "/closure",
            version=client.get(p).json()["version"],
            reason="No credit warranted",
        ).status_code
        == 200
    )
    final = client.get(p).json()
    assert final["status"] == "Closed" and not final["data"]["actions"]


def test_component_frozen_for_second_case(client):
    first, row = investigated(client)
    answer(client, first, row)
    second, row = investigated(client)
    answer(client, second, row)
    assert propose(client, first, "6000.00", "timeout").status_code == 200
    assert propose(client, second, "6000.00").status_code == 200
    approve(client, first)
    approve(client, second)
    drain()
    outcomes = [
        client.get(p).json()["data"]["actions"][0]["status"] for p in (first, second)
    ]
    assert sorted(outcomes) == ["invalidated", "verified"]
    assert client.get("portfolio").json()["verified"] == "6000.00"


def test_released_after_rejection(client):
    p, row = investigated(client)
    answer(client, p, row)
    assert propose(client, p, "8500", "rejected").status_code == 200
    approve(client, p)
    drain()
    assert propose(client, p, "10000").status_code == 200


def test_wrong_scope_and_precision(client):
    p, row = investigated(client)
    row = answer(client, p, row)
    for allocation in (
        {"insurance": "100"},
        {"fee": "1.005"},
        {"fee": "1e3"},
        {"fee": "0.00"},
        {"fee": "1", "insurance": "1"},
        {},
    ):
        assert post(
            client,
            p + "/proposals",
            version=row["version"],
            kind="adjustment",
            allocations=allocation,
        ).status_code in (409, 422)
    assert not client.get(p).json()["data"]["actions"]


def test_prior_entry_mutation_blocks_readback(client, monkeypatch):
    from backend.packages.integrations.sandbox import Sandbox

    p, row = investigated(client)
    answer(client, p, row)
    assert propose(client, p, "3500").status_code == 200
    approve(client, p)
    drain()
    assert propose(client, p, "1500").status_code == 200
    approve(client, p)
    original = Sandbox.read_loan

    def changed(bank):
        result = original(bank)
        # Keep amounts and cumulative total unchanged.
        result["entries"][1]["id"] = "different-entry"
        return result

    monkeypatch.setattr(Sandbox, "read_loan", changed)
    drain()
    assert client.get(p).json()["data"]["actions"][-1]["status"] == "exception"
    assert propose(client, p, "1500").status_code == 409


def test_new_schedule_evidence(client, tmp_path, monkeypatch):
    from base64 import b64encode

    from datasets.layout_v2 import write_record
    from tests.agent_evaluation.test_planner import respond

    folder = tmp_path / "DEMO-MSME-002" / "schedule"
    folder.mkdir(parents=True)
    monkeypatch.setattr(routes, "replacement_catalog", tmp_path)
    p, row = investigated(client, "clean")
    for count in ("35", "36"):
        pdf = folder / f"{count}.pdf"
        write_record(
            pdf,
            "schedule",
            {
                "loan": "DEMO-MSME-002",
                "currency": "INR",
                "date": "2026-12-01",
                "frequency": "Monthly",
                "instalments": count,
            },
        )
        assert (
            post(
                client,
                p + "/documents/replacement",
                kind="schedule",
                version=row["version"],
                pdf=b64encode(pdf.read_bytes()).decode(),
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
        if row["data"].get("question"):
            row = respond(client, p, row, "I have no further evidence")
    assert row["data"]["result"]["findings"] == []
    client.headers["x-role"] = "reviewer"
    assert (
        post(
            client, p + "/closure", version=row["version"], reason="Premature closure"
        ).status_code
        == 409
    )
    assert (
        disposition(client, p, "schedule", "resolved_by_new_evidence").status_code
        == 200
    )
    assert (
        post(
            client,
            p + "/closure",
            version=client.get(p).json()["version"],
            reason="Updated schedule matches sanction",
        ).status_code
        == 200
    )


def test_pending_and_task_cannot_settle(client):
    from conftest import proposal

    p, path, args = proposal(client, "review_task")
    assert disposition(client, p, "fee", "verified_correction").status_code == 409
    assert post(client, path, decision="approve", **args).status_code == 200
    drain()
    assert disposition(client, p, "fee", "verified_correction").status_code == 409
    assert (
        post(
            client,
            p + "/closure",
            version=client.get(p).json()["version"],
            reason="Task delivered",
        ).status_code
        == 409
    )


def test_replayed_and_wrong_approval(client):
    from conftest import proposal

    p, path, args = proposal(client)
    client.headers["x-role"] = "analyst"
    assert post(client, path, decision="approve", **args).status_code == 403
    client.headers["x-role"] = "reviewer"
    assert (
        post(
            client, path, decision="approve", **dict(args, digest="different")
        ).status_code
        == 409
    )
    assert post(client, path, decision="approve", **args).status_code == 200
    assert post(client, path, decision="approve", **args).status_code == 409
    drain()
    assert (
        len(client.get(p).json()["data"]["actions"][0]["verification"]["entries"]) == 2
    )


def test_expired_at_dispatch_releases_exact_reservation(client, monkeypatch):
    from types import SimpleNamespace

    from backend.worker.tasks import execute

    p, row = investigated(client)
    answer(client, p, row)
    assert propose(client, p, "8000").status_code == 200
    approve(client, p)
    tick()
    action = client.get(p).json()["data"]["actions"][0]
    assert action["status"] == "admitted"
    monkeypatch.setattr(
        execute, "time", SimpleNamespace(time=lambda: action["payload"]["expires"] + 1)
    )
    drain()
    assert client.get(p).json()["data"]["actions"][0]["status"] == "invalidated"
    assert propose(client, p, "10000").status_code == 200
