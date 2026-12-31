import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from types import SimpleNamespace

import httpx
import pytest
from conftest import drain, investigated, opened, post, proposal
from pydantic import SecretStr
from reportlab.pdfgen.canvas import Canvas

from backend.api.app.core.db import engine, ledger, select
from backend.packages.agents.investigation import hypotheses
from backend.packages.ai_gateway.sarvam import client as sarvam
from backend.packages.ai_gateway.schemas.documents import parse
from backend.worker.tasks import execute
from datasets.generate import root


def test_unmatched_blank():
    pdf = (root / "disputed/kfs.pdf").read_bytes()
    assert parse(pdf, "kfs", "other", "doc", "actor")["status"] == "review"
    blank = BytesIO()
    c = Canvas(blank)
    c.showPage()
    c.save()
    assert parse(blank.getvalue(), "kfs", "other", "doc", "actor")["status"] == "review"


def test_expired(client, monkeypatch):
    p, path, args = proposal(client)
    post(client, path, decision="approve", **args)
    monkeypatch.setattr(
        execute, "time", SimpleNamespace(time=lambda: time.time() + 901)
    )
    drain()
    assert client.get(p).json()["data"]["actions"][0]["status"] == "invalidated"
    with engine.connect() as c:
        assert (
            len(c.execute(select(ledger).where(ledger.c.cid == args["case"])).all())
            == 1
        )


def test_concurrency(client):
    p, r = opened(client)

    def change(v):
        return post(
            client,
            p + "/corrections",
            version=r["version"],
            kind="kfs",
            field="fee",
            value=v,
            reason="Recheck evidence",
        ).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(change, ["8000", "9000"])) == [200, 409]


def test_denied_citation(monkeypatch):
    monkeypatch.setattr(hypotheses.cfg, "mode", "live")
    monkeypatch.setattr(
        hypotheses,
        "hypothesize",
        lambda c: (
            {
                "hypotheses": ["matching charges"],
                "next": "review",
                "evidence": ["invented"],
            },
            {},
        ),
    )
    with pytest.raises(ValueError):
        hypotheses.suggest({"links": [], "findings": []})


def test_retry(monkeypatch):
    calls = []

    def limited(*a, **k):
        calls.append(1)
        return httpx.Response(
            429, request=httpx.Request("GET", "https://api.sarvam.ai")
        )

    monkeypatch.setattr(sarvam.cfg, "mode", "live")
    monkeypatch.setattr(sarvam.cfg, "sarvam_key", SecretStr("test"))
    monkeypatch.setattr(sarvam.pool, "request", limited)
    monkeypatch.setattr(sarvam, "time", SimpleNamespace(sleep=lambda _: None))
    with pytest.raises(httpx.HTTPStatusError):
        sarvam.call("/speech-to-text")
    assert len(calls) == 3


def test_borrower_contract(client):
    p, r = investigated(client)
    client.headers["x-role"] = "borrower"
    data = client.get(p).json()["data"]
    assert data["run"] == r["data"]["run"]
    assert "actions" not in data and "docs" not in data
    assert client.get(p + "/evidence").status_code == 403
    assert (
        client.get("documents/" + r["data"]["docs"]["kfs"]["id"] + "/file").status_code
        == 403
    )


def test_idempotent_create(client):
    def create(v):
        return client.post(
            "cases", headers={"Idempotency-Key": "create-once"}, json={"variant": v}
        )

    assert create("clean").json() == create("clean").json()
    assert create("ambiguous").status_code == 409
    assert len(client.get("cases").json()) == 1


def test_regulatory_search(client):
    p, _r = investigated(client)
    path = p + "/regulations/348(4)"
    assert client.get(path + "?q=receipts").json()["version"] == "2026-10-01"
    assert client.get(path + "?q=unrelated").status_code == 404
    assert client.get(p + "/regulations/349").status_code == 404
    client.headers["x-role"] = "borrower"
    assert client.get(path).status_code == 403


def test_visible_worker_failure(client, monkeypatch):
    from backend.worker import worker

    p = "cases/" + post(client, "cases").json()["id"]
    post(client, p + "/documents", version=1)

    def timeout(*args):
        raise TimeoutError()

    monkeypatch.setattr(worker, "extract", timeout)
    drain()
    assert "manual review" in client.get(p).json()["data"]["error"]
    assert post(client, p + "/investigations", version=8).status_code == 409
