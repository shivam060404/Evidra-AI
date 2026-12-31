from copy import deepcopy

from conftest import drain, investigated, post, proposal

from backend.packages.financial_engine.reconcile import reconcile


def test_partial_and_remedy(client):
    _, row = investigated(client)
    d = row["data"]
    assert d["result"]["remedy"] == "10000.00"
    assert d["result"]["checks"]["consent"] == "insufficient evidence"
    assert d["result"]["checks"]["premium"] == "matched"
    docs = deepcopy(d["docs"])
    del docs["insurance"]
    r = reconcile(docs, d["loan"])
    assert r["checks"]["fee"] == "mismatch"
    assert r["checks"]["premium"] == "insufficient evidence"
    assert r["remedy"] is None and r["review"] is None
    docs = deepcopy(d["docs"])
    docs["insurance"]["fields"]["premium"]["value"] = "100.00"
    r = reconcile(docs, d["loan"])
    assert r["checks"]["premium"] == "mismatch" and r["remedy"] is None


def test_policy_drift_before_admission(client, monkeypatch):
    from backend.packages.rules_engine import policy

    p, path, args = proposal(client)
    assert post(client, path, decision="approve", **args).status_code == 200
    monkeypatch.setattr(policy, "version", "new-release")
    drain()
    assert client.get(p).json()["data"]["actions"][0]["status"] == "invalidated"


def test_shared_components(client):
    investigated(client)
    investigated(client)
    totals = client.get("portfolio").json()
    assert totals["review"] == "35000.00" and totals["deductions"] == "45000.00"


def test_registry_scope_and_history(client, monkeypatch, tmp_path):
    from backend.api.app.core.db import engine
    from backend.api.app.regulations.registry import decision
    from backend.packages.retrieval import clauses

    p, row = investigated(client)
    d = row["data"]
    report = p + "/report?version=" + str(row["version"])
    original = client.get(report)
    assert original.status_code == 200 and "sandbox review aid" in original.text
    with engine.connect() as c:
        assert decision(c, d)["release_id"]
        for field in ("institution", "jurisdiction", "product"):
            other = deepcopy(d)
            other["scope"][field] = "unregistered"
            assert decision(c, other)["release_id"] is None
        other = deepcopy(d)
        other["docs"]["sanction"]["fields"]["date"]["value"] = "2026-09-30"
        assert decision(c, other)["release_id"] is None
        monkeypatch.setattr(clauses, "source", tmp_path / "missing")
        assert decision(c, d)["release_id"] is None
    assert client.get(report).content == original.content


def test_disabled_at_dispatch(client, monkeypatch):
    from conftest import tick

    from backend.api.app.core.settings import cfg

    p, path, args = proposal(client)
    assert post(client, path, decision="approve", **args).status_code == 200
    tick()
    assert client.get(p).json()["data"]["actions"][0]["status"] == "admitted"
    monkeypatch.setattr(cfg, "fee_adjustments", False)
    drain()
    assert client.get(p).json()["data"]["actions"][0]["status"] == "invalidated"
    assert client.get("portfolio").json()["verified"] == "0.00"


def test_invalid_source_routes_clean_record_to_staff(client, tmp_path, monkeypatch):
    from backend.packages.retrieval import clauses

    monkeypatch.setattr(clauses, "source", tmp_path / "missing")
    p, row = investigated(client, "clean")
    assert row["data"]["available_actions"] == ["review_task"]
    client.headers["x-role"] = "reviewer"
    assert (
        post(
            client,
            p + "/closure",
            version=row["version"],
            dispositions={},
            reason="Clean arithmetic",
        ).status_code
        == 409
    )


def test_fee_only_can_close(client, tmp_path, monkeypatch):
    from backend.api.app.documents import routes
    from datasets.layout_v2 import write_bundle, write_record

    folder = tmp_path / "disputed"
    write_bundle(folder)
    common = {
        "loan": "DEMO-MSME-001",
        "date": "2026-12-01",
        "currency": "INR",
        "premium": "0.00",
    }
    write_record(folder / "insurance.pdf", "insurance", common)
    write_record(
        folder / "statement.pdf",
        "statement",
        {
            **common,
            "transaction": "SYN-123",
            "credit": "9,80,000.00",
            "fee": "20,000.00",
        },
    )
    monkeypatch.setattr(routes, "root", tmp_path)
    p, row = investigated(client)
    assert row["data"]["result"]["findings"] == ["fee"]
    assert (
        post(
            client, p + "/actions", version=row["version"], kind="adjustment"
        ).status_code
        == 200
    )
    client.headers["x-role"] = "reviewer"
    row = client.get(p).json()
    action = row["data"]["actions"][0]
    assert (
        post(
            client,
            "approvals/" + action["id"] + "/decisions",
            case=row["id"],
            version=row["version"],
            decision="approve",
            digest=action["digest"],
            reason="Fee evidence checked",
        ).status_code
        == 200
    )
    drain()
    row = client.get(p).json()
    assert row["status"] == "Verified"
    assert (
        post(
            client,
            p + "/closure",
            version=row["version"],
            dispositions={"fee": "Credit verified"},
            reason="Single correction reconciled",
        ).status_code
        == 200
    )
