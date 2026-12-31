import json

import pytest

from backend.api.app.core.settings import Settings
from backend.packages.ai_gateway.sarvam import client, smoke
from backend.packages.ai_gateway.schemas import documents


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setattr(documents.cfg, "mode", "live")
    fields = {
        "loan": "DEMO-MSME-001",
        "date": "2026-12-01",
        "currency": "INR",
        "rate": "11.50%",
        "months": "36",
        "fee": "10000",
    }
    annotations = {
        k: {"confidence": 0.97, "sources": [{"page_num": 1, "filename": "source.pdf"}]}
        for k in fields
    }
    response = {
        "result": fields,
        "annotations": annotations,
        "usage": {
            "pages_total": 1,
            "pages_processed": 1,
            "pages_succeeded": 1,
            "pages_failed": 0,
            "private": "omit",
        },
        "job_id": "synthetic",
    }
    calls = []

    def send(path, method="POST", **kwargs):
        if method == "POST":
            assert path == "/doc-ai/v1/job/extract"
            assert set(json.loads(kwargs["data"]["schema"])["properties"]) == set(
                fields
            )
            calls.append(kwargs["idempotency_key"])
            return {"job_id": "synthetic"}
        if path.endswith("/status"):
            return {"status": "completed"}
        assert path.endswith("/results")
        return response

    monkeypatch.setattr(client, "call", send)
    return response, calls


def test_one_page_redaction(provider):
    _response, calls = provider
    summary = smoke.run()
    assert summary["fields"]["loan"]["value"] == "DEMO-MSME-001"
    assert summary["fields"]["fee"] == {
        "value": "10000.00",
        "confidence": 0.97,
        "page": 1,
        "text": "Fee: 10,000.00",
    }
    assert "omit" not in json.dumps(summary) and "job_id" not in summary
    assert len(calls) == 1
    smoke.run()
    assert calls[0] == calls[1]


@pytest.mark.parametrize(
    "case",
    [
        "empty",
        "usage",
        "missing",
        "wrong_file",
        "wrong_page",
        "boolean",
        "no_confidence",
        "null",
        "wrong_fee",
        "wrong_loan",
    ],
)
def test_unverified_response(provider, case):
    response, _ = provider
    annotation = response["annotations"]["fee"]
    source = annotation["sources"][0]
    if case == "empty":
        response.clear()
    if case == "usage":
        response["usage"]["pages_failed"] = 1
    if case == "missing":
        annotation["sources"] = []
    if case == "wrong_file":
        source["filename"] = "another.pdf"
    if case == "wrong_page":
        source["page_num"] = 2
    if case == "boolean":
        source["page_num"] = True
    if case == "no_confidence":
        annotation["confidence"] = 0
    if case == "null":
        response["result"]["fee"] = None
    if case == "wrong_fee":
        response["result"]["fee"] = "10000.01"
    if case == "wrong_loan":
        response["result"]["loan"] = "other"
    with pytest.raises(ValueError):
        smoke.run()


def test_key_precedence(monkeypatch):
    monkeypatch.setenv("SARVAM_KEY", "legacy")
    monkeypatch.setenv("SARVAM_API_KEY", "preferred")
    assert Settings(_env_file=None).sarvam_key.get_secret_value() == "preferred"
    monkeypatch.delenv("SARVAM_API_KEY")
    assert Settings(_env_file=None).sarvam_key.get_secret_value() == "legacy"


def test_smoke_refuses_replay():
    with pytest.raises(ValueError, match="Live mode required"):
        smoke.run()


def test_dns_diagnostic(monkeypatch):
    import socket

    import httpx

    def fail():
        cause = socket.gaierror(8, "private resolver text")
        req = httpx.Request("POST", "https://api.sarvam.ai/doc-ai/v1/job/extract")
        raise httpx.ConnectError("private connection text", request=req) from cause

    monkeypatch.setattr(smoke.cfg, "mode", "live")
    monkeypatch.setattr(smoke, "run", fail)
    with pytest.raises(SystemExit) as caught:
        smoke.main()
    message = str(caught.value)
    assert "KFS upload" in message and "DNS" in message and "error 8" in message
    assert "private" not in message


def test_error_redaction():
    import ssl

    import httpx

    from backend.packages.ai_gateway.sarvam.errors import explain, stage

    req = httpx.Request("GET", "https://api.sarvam.ai/doc-ai/v1/job/private/status")
    res = httpx.Response(403, request=req, text="private")
    error = httpx.HTTPStatusError("private", request=req, response=res)
    assert stage(error) == "Job polling"
    assert explain(error) == "HTTP 403 · Access denied"
    assert "certificate" in explain(ssl.SSLCertVerificationError())
    assert "denied" in explain(PermissionError())


def test_reject_substituted_job(monkeypatch):
    monkeypatch.setattr(
        client,
        "call",
        lambda *_args, **_kwargs: {"job_id": "different", "status": "completed"},
    )
    with pytest.raises(ValueError, match="job mismatch"):
        client.status("expected")
    with pytest.raises(ValueError, match="job mismatch"):
        client.results("expected")
