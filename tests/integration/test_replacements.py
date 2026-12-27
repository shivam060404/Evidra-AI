from base64 import b64encode

from conftest import drain, post, proposal
from reportlab.pdfgen.canvas import Canvas

from backend.api.app.documents import routes
from backend.api.app.core.db import engine, ledger, select


def test_replacement_quarantine_and_approval_invalidation(
    client, tmp_path, monkeypatch
):
    path, decision, args = proposal(client)
    assert post(client, decision, decision="approve", **args).status_code == 200
    client.headers["x-role"] = "analyst"
    initial = client.get(path).json()
    old = initial["data"]["docs"]["agreement"]["id"]
    original = client.get(f"documents/{old}/file").content
    target = path + "/documents/replacement"

    reject = post(
        client, target, kind="agreement", version=initial["version"], pdf="eA=="
    )
    assert reject.json()["status"] == "quarantined"
    rejected = client.get(path).json()
    assert rejected["data"]["docs"]["agreement"]["id"] == old
    assert rejected["data"]["actions"][0]["status"] == "approved"

    catalog = tmp_path / "catalog"
    approved = catalog / "DEMO-MSME-001/agreement/new.pdf"
    approved.parent.mkdir(parents=True)
    pdf = Canvas(str(approved))
    for i, line in enumerate(
        [
            "Loan agreement",
            "Loan: DEMO-MSME-001",
            "Currency: INR",
            "Date: 2026-12-01",
            "Months: 36",
            "Rate: 11.50%",
            "Fee: 21,500.00",
        ]
    ):
        pdf.drawString(60, 720 - 24 * i, line)
    pdf.save()
    monkeypatch.setattr(routes, "replacement_catalog", catalog)
    encoded = b64encode(approved.read_bytes()).decode()
    changed = post(
        client, target, kind="agreement", version=rejected["version"], pdf=encoded
    )
    assert changed.json()["status"] == "queued"
    drain()
    final = client.get(path).json()
    assert final["status"] == "Investigating"
    assert not final["data"].get("snapshot")
    assert final["data"]["actions"][0]["status"] == "invalidated"
    doc = final["data"]["docs"]["agreement"]
    assert doc["status"] == "ready" and doc["supersedes"] == old
    assert doc["fields"]["fee"]["version"] == 2
    assert doc["fields"]["fee"]["value"] == "21500.00"
    assert client.get(f"documents/{old}/file").content == original
    duplicate = post(
        client, target, kind="agreement", version=final["version"], pdf=encoded
    )
    assert duplicate.json()["status"] == "duplicate"
    with engine.connect() as c:
        assert (
            len(c.execute(select(ledger).where(ledger.c.cid == args["case"])).all())
            == 1
        )
