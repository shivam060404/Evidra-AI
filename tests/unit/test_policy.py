from backend.packages.retrieval import clauses
from backend.packages.rules_engine.kfs import evaluate
from backend.packages.rules_engine.policy import authorize


def test_policy(monkeypatch, tmp_path):
    assert authorize("issue a refund", "analyst", "Review") == "UNKNOWN_TOOL"
    assert authorize("dispatch", "worker", "Executing") == "APPROVAL_REQUIRED"
    assert evaluate({}, "2026-12-01", "NBFC")[0]["status"] == "not applicable"
    assert evaluate({}, "2024-01-01")[0]["status"] == "not applicable"
    assert not clauses.lookup("348(57)")
    monkeypatch.setattr(clauses, "source", tmp_path / "missing")
    assert all(
        x["status"] == "review required"
        for x in evaluate({"review": "0", "links": [], "findings": []}, "2026-12-01")
    )


def test_registered_rule_version_rejects_modified_source(tmp_path, monkeypatch):
    original = clauses.lookup("348(4)")
    assert original["source_digest"]
    assert original["review_status"] == "independent review pending"
    modified = tmp_path / "rbi.json"
    modified.write_bytes(clauses.source.read_bytes() + b"\n")
    monkeypatch.setattr(clauses, "source", modified)
    assert clauses.lookup("348(4)") is None
