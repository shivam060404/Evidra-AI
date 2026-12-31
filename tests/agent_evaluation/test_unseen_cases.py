"""Exercise new synthetic PDFs through the real API, queue, parser and replay graph."""

import pytest
from conftest import investigated, post

from backend.api.app.documents import routes as documents
from datasets.release_cases import write_bundle


@pytest.mark.parametrize(
    "mismatch", [False, True], ids=["matching", "multiple-conflicts"]
)
def test_unseen_bundle(client, tmp_path, monkeypatch, mismatch):
    # The same selection is used for both outcomes. Only the source PDFs differ.
    bundle = tmp_path / "disputed"
    bundle.mkdir()
    monkeypatch.setattr(documents, "root", tmp_path)
    write_bundle(bundle, mismatch=mismatch, loan="DEMO-MSME-001")

    path, row = investigated(client, variant="disputed")
    data = row["data"]
    assert data["mode"] == "replay"
    assert all(doc["status"] == "ready" for doc in data["docs"].values())
    assert data["suggestion"]["model"] == "fixture-replay"
    assert data["suggestion"]["usage"] == {}
    assert not data["actions"]
    if mismatch and data["planner_mode"] == "active":
        assert row["status"] == "AwaitingEvidence" and data["question"] == "terms"
        assert set(data["affected"]) == {"rate", "months", "schedule"}
    else:
        assert row["status"] == "Review" and not data.get("question")
    result = data["result"]
    assert (
        result["review"] == "0.00"
    )  # The residual is not a fee or insurance adjustment.
    if mismatch:
        assert result["findings"] == ["rate", "months", "schedule", "residual"]
        assert result["residual"] == "999.75"
        assert "adjustment" not in data.get("available_actions", [])
        assert set(data["suggestion"]["hypotheses"]) >= {
            "rate amendment omitted",
            "tenure amendment omitted",
            "schedule version mismatch",
            "unitemized deduction",
        }
        facts = {
            field["id"]
            for doc in data["docs"].values()
            for field in doc["fields"].values()
        }
        linked_ids = {
            fact
            for link in result["links"]
            if link["relation"] == "contradicts"
            for fact in link["facts"]
        }
        assert set(data["suggestion"]["evidence"]) == linked_ids <= facts
    else:
        assert result["findings"] == []
        assert result["residual"] == "0.00"
        assert data["available_actions"] == []
    assert (
        post(
            client, path + "/actions", kind="adjustment", version=row["version"]
        ).status_code
        == 409
    )
