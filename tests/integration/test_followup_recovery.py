from conftest import answer, drain, investigated, post, proposal

from backend.api.app.documents import routes
from backend.worker.tasks import execute
from datasets.release_cases import write_bundle
from datasets.generate import titles
from reportlab.pdfgen.canvas import Canvas


def test_reviewer_followup_resumes_once(client):
    path, decision, args = proposal(client)
    run = client.get(path).json()["data"]["run"]
    assert post(client, decision, decision="request", **args).status_code == 200
    waiting = client.get(path).json()
    assert waiting["status"] == "AwaitingEvidence"
    assert waiting["data"]["question"] == "reviewer"
    after = answer(client, path, waiting)
    assert after["status"] == "Review"
    assert after["data"]["run"] == run
    assert [m["question"] for m in after["data"]["messages"]] == [
        "authorization",
        "reviewer",
    ]
    assert after["data"]["actions"][0]["status"] == "evidence requested"


def test_multiple_issues_same_run(client, tmp_path, monkeypatch):
    bundle = tmp_path / "disputed"
    docs = write_bundle(bundle, mismatch=True, loan="DEMO-MSME-001")
    for kind in ("insurance", "statement"):
        docs[kind]["premium"] = "100.00"
        pdf = Canvas(str(bundle / f"{kind}.pdf"))
        pdf.drawString(72, 750, titles[kind])
        fields = dict(
            loan="DEMO-MSME-001", currency="INR", date="2026-12-21", **docs[kind]
        )
        for i, (field, value) in enumerate(fields.items()):
            pdf.drawString(72, 700 - 24 * i, f"{field.title()}: {value}")
        pdf.save()
    monkeypatch.setattr(routes, "root", tmp_path)
    path, first = investigated(client)
    assert first["data"]["question"] == "authorization"
    second = answer(client, path, first)
    assert second["status"] == "AwaitingEvidence"
    assert second["data"]["question"] == "terms"
    assert second["data"]["question_id"] != first["data"]["question_id"]
    third = answer(client, path, second)
    assert third["data"]["question"] == "receipt"
    after = answer(client, path, third)
    assert after["status"] == "Review"
    assert after["data"]["run"] == first["data"]["run"]
    assert after["data"]["clarification_counts"] == {
        "authorization": 1,
        "terms": 1,
        "receipt": 1,
    }
    assert set(after["data"]["escalation"]["findings"]) == set(
        first["data"]["result"]["findings"]
    )
    assert after["data"]["available_actions"] == ["review_task"]


def test_terminal_verification_can_recover_without_dispatch(client, monkeypatch):
    path, decision, args = proposal(client)
    assert post(client, decision, decision="approve", **args).status_code == 200
    with monkeypatch.context() as fail:

        def unavailable(*args):
            raise ValueError("read-back unavailable")

        fail.setattr(execute, "verify", unavailable)
        drain()
    failed = client.get(path).json()
    action = failed["data"]["actions"][0]
    assert failed["status"] == "Review" and action["status"] == "unknown"
    assert action["manual_review"]
    recovery = path + "/actions/" + action["id"] + "/reconciliation"
    assert (
        post(
            client,
            recovery,
            reason="Recheck terminal failure",
            version=failed["version"],
        ).status_code
        == 202
    )
    drain()
    result = client.get(path).json()["data"]["actions"][0]
    assert result["status"] == "verified"
    assert sorted(e["amount"] for e in result["verification"]["entries"]) == [
        "35000.00",
        "955000.00",
    ]
    assert not result.get("recovery_pending")


def test_terminal_document_status_is_not_requeued(client, monkeypatch):
    from backend.worker import worker
    from backend.worker.tasks.extract import ProviderExtractionFailed

    path = "cases/" + post(client, "cases").json()["id"]
    assert post(client, path + "/documents", version=1).status_code == 202

    def failed(*unused):
        raise ProviderExtractionFailed("terminal provider state")

    monkeypatch.setattr(worker, "extract", failed)
    drain()
    row = client.get(path).json()
    assert all(
        d["status"] == "failed" and not d["retryable"]
        for d in row["data"]["docs"].values()
    )
    assert (
        post(client, path + "/documents/retry", version=row["version"]).status_code
        == 409
    )
