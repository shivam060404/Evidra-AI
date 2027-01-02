from base64 import b64encode

from conftest import drain, post, proposal

from backend.api.app.core.db import engine, ledger, select
from backend.api.app.documents import routes
from datasets.replacement import agreement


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
    approved = agreement(catalog)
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
    assert (
        post(client, path + "/investigations", version=final["version"]).status_code
        == 202
    )
    drain()
    entries = client.get(path + "/timeline").json()["history"]
    fee = next(x for x in entries if x["current"] and x["issue"] == "fee")
    assert "agreement replaced" in fee["cause"]
    previous = next(x for x in fee["previous"] if x["document"] == "agreement")
    current = next(x for x in fee["sources"] if x["document"] == "agreement")
    assert previous["document_id"] == old and previous["value"] == "20000.00"
    assert current["version"] == 2 and current["value"] == "21500.00"
