"""Rollback behavior with adaptive planning disabled."""

import shutil

import pytest
from conftest import drain, investigated, post

from backend.api.app.documents import routes
from datasets.release_cases import write_bundle


@pytest.fixture(autouse=True)
def baseline_policy(monkeypatch):
    from backend.api.app.core.settings import cfg

    monkeypatch.setattr(cfg, "planner_mode", "off")


def test_v1_opposite_replies_route_identically(client):
    # Preserve the original routing policy for rollback comparisons.
    outcomes = []
    for reply in ("I have the signed authorization.", "I did not agree."):
        path, row = investigated(client)
        assert row["data"]["question"] == "authorization"
        client.headers["x-role"] = "borrower"
        response = post(
            client,
            f"investigations/{row['data']['run']}/clarifications",
            case=row["id"],
            version=row["version"],
            language="en-IN",
            text=reply,
            confirmed=True,
        )
        assert response.status_code == 202
        drain()
        client.headers["x-role"] = "analyst"
        updated = client.get(path).json()
        data = updated["data"]
        assert data["result"] == row["data"]["result"]
        assert not data["actions"]
        outcomes.append((updated["status"], data["next"], data.get("question")))
    assert outcomes == [("Review", "review", None)] * 2


@pytest.mark.parametrize("issue", ["residual", "schedule"])
def test_v1_isolated_discrepancy(client, tmp_path, monkeypatch, issue):
    # Exchange one synthetic PDF while keeping loan and version identifiers aligned.
    bundle = tmp_path / "disputed"
    alternate = tmp_path / "alternate"
    write_bundle(
        bundle,
        mismatch=False,
        loan="DEMO-MSME-001",
        statement_credit="5,03,800.25" if issue == "residual" else None,
    )
    if issue == "schedule":
        write_bundle(alternate, mismatch=True, loan="DEMO-MSME-001")
        shutil.copyfile(alternate / "schedule.pdf", bundle / "schedule.pdf")
    monkeypatch.setattr(routes, "root", tmp_path)
    path, row = investigated(client)
    data = row["data"]
    assert data["result"]["findings"] == [issue]
    assert data["result"]["review"] == "0.00"
    assert row["status"] == "Review"
    assert not data.get("question")
    assert data["available_actions"] == ["review_task"]
    if issue == "residual":  # Phase 4 should request receipt evidence.
        assert data["result"]["residual"] == "999.75"
    else:  # Phase 5 should support an evidenced non-monetary disposition.
        client.headers["x-role"] = "reviewer"
        response = post(
            client,
            path + "/closure",
            version=row["version"],
            dispositions={"schedule": "Schedule correction reviewed"},
            reason="No payment needed",
        )
        assert response.status_code == 409
        assert response.json()["detail"] == "Verification required"
