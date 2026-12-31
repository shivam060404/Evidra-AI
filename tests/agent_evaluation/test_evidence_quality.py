"""Phase 2 evidence boundaries, exercised on synthetic cases only."""

import pytest
from conftest import investigated

from backend.api.app.documents import routes
from backend.packages.agents.investigation import hypotheses
from backend.packages.ai_gateway.schemas.documents import read_lines


@pytest.mark.parametrize(
    "kind,field", [("statement", "fee"), ("kfs", "loan"), ("insurance", "premium")]
)
def test_insurance_request_needs_actual_statement_deduction(
    client, monkeypatch, kind, field
):
    _, row = investigated(client)
    data = row["data"]
    bad = data["docs"][kind]["fields"][field]["id"]

    def wrong(context):
        return {
            "hypotheses": [next(h for h in context["options"] if "authorization" in h)],
            "next": "authorization",
            "evidence": [bad],
        }, {}

    monkeypatch.setattr(hypotheses.cfg, "mode", "live")
    monkeypatch.setattr(hypotheses, "hypothesize", wrong)
    with pytest.raises(ValueError):
        hypotheses.suggest(data["result"], data["docs"])


def test_legacy_disclosure_unknown_and_no_identity_citation(client):
    _, row = investigated(client)
    data = row["data"]
    assert data["docs"]["kfs"]["format_version"] == 1
    assert data["result"]["disclosure"]["state"] == "unknown"
    assert data["result"]["authorization"] == "unknown"
    assert (
        data["docs"]["kfs"]["fields"]["loan"]["id"]
        not in data["suggestion"]["evidence"]
    )
    for link in data["result"]["links"]:
        assert [loc["id"] for loc in link["locators"]] == link["facts"]
        assert all(
            loc["page"] == loc["version"] == 1 and loc["purpose"]
            for loc in link["locators"]
        )


@pytest.mark.parametrize(
    "disclosure,state",
    [
        ("NONE", "absent"),
        ("19000.00", "contradictory"),
        ("25000.00", "matched"),
        ("Unreadable", "unreadable"),
        (None, "unknown"),
    ],
)
def test_scoped_disclosure(client, monkeypatch, tmp_path, disclosure, state):
    from datasets.layout_v2 import write_bundle

    write_bundle(tmp_path / "disputed", disclosure=disclosure)
    monkeypatch.setattr(routes, "root", tmp_path)
    _, row = investigated(client)
    data = row["data"]
    assert data["result"]["disclosure"]["state"] == state
    assert data["result"]["authorization"] == "unknown"
    assert data["docs"]["schedule"]["fields"]["frequency"]["value"] == "Monthly"
    assert data["docs"]["agreement"]["fields"]["amendment"]["value"] == "NONE"
    if state in {"unknown", "unreadable"}:
        assert data["docs"]["kfs"]["status"] == "review"
        assert data["result"]["review"] is None
    else:
        coverage = data["result"]["disclosure"]["coverage"]
        assert coverage["document_id"] == data["docs"]["kfs"]["id"]
        assert coverage["field"] == "disclosure" and coverage["page"] == 1


def test_strict_layout():
    lines = [
        "EVIDRA SYNTHETIC / 2",
        "Key Facts Statement",
        "Loan = DEMO-MSME-001",
        "END RECORD",
    ]
    assert read_lines(lines + ["Fee = 100.00"], "kfs") is None
    assert read_lines(lines[:3] + [lines[2], lines[3]], "kfs") is None
    assert read_lines(["EVIDRA SYNTHETIC / 3", *lines[1:]], "kfs") is None


def test_catalog_is_scoped(client, tmp_path, monkeypatch):
    from datasets.replacement import agreement

    monkeypatch.setattr(routes, "replacement_catalog", tmp_path)
    path, _ = investigated(client)
    assert client.get(path).json()["data"]["replacement_kinds"] == []
    approved = agreement(tmp_path)
    assert client.get(path).json()["data"]["replacement_kinds"] == ["agreement"]
    assert (
        "replacement_kinds"
        not in client.get(path, headers={"x-role": "reviewer"}).json()["data"]
    )
    client.headers["x-role"] = "borrower"
    assert not client.get(path).json()["data"]["can_attach"]
    folder = approved.parent.parent / "attachments"
    folder.mkdir()
    (folder / "link.pdf").symlink_to(approved)
    assert not client.get(path).json()["data"]["can_attach"]
    (folder / "approved.pdf").write_bytes(approved.read_bytes())
    assert client.get(path).json()["data"]["can_attach"]


def test_stale_locator_is_rejected(client):
    _, row = investigated(client)
    data = row["data"]
    data["docs"]["statement"]["version"] = 2
    with pytest.raises(ValueError):
        hypotheses.suggest(data["result"], data["docs"])


def test_legacy_checkpoint_resume(client):
    from conftest import answer

    from backend.api.app.core.db import cases, engine
    from backend.packages.financial_engine.reconcile import reconcile

    path, row = investigated(client)
    data = row["data"]
    with engine.begin() as c:
        state = c.scalar(
            cases.select()
            .with_only_columns(cases.c.data)
            .where(cases.c.id == row["id"])
        )
        state["result"] = reconcile(data["docs"], data["loan"], legacy=True)
        c.execute(cases.update().where(cases.c.id == row["id"]).values(data=state))
    assert answer(client, path, row)["status"] == "Review"


def test_replacement_keeps_archived_source_private(client, monkeypatch, tmp_path):
    from base64 import b64encode

    from conftest import drain, post

    from datasets.replacement import agreement

    path, row = investigated(client)
    source = row["data"]["docs"]["agreement"]["id"]
    url = f"documents/{source}/file"
    original = client.get(url).content
    monkeypatch.setattr(routes, "replacement_catalog", tmp_path)
    raw = agreement(tmp_path).read_bytes()
    assert (
        post(
            client,
            path + "/documents/replacement",
            kind="agreement",
            version=row["version"],
            pdf=b64encode(raw).decode(),
        ).json()["status"]
        == "queued"
    )
    drain()
    assert client.get(url, headers={"x-role": "reviewer"}).content == original
    assert client.get(url, headers={"x-role": "borrower"}).status_code == 403
    assert client.get(url, headers={"x-bank": "Nila Bank"}).status_code == 404


def test_layout_switch_and_provider_disagreement(tmp_path, monkeypatch):
    from backend.packages.ai_gateway.schemas import documents
    from backend.packages.shared.locators import disclosure
    from datasets.layout_v2 import write_bundle

    write_bundle(tmp_path)
    original = (tmp_path / "kfs.pdf").read_bytes()
    raw, _ = documents.read_source(original, "kfs")
    with monkeypatch.context() as off:
        off.setattr(documents.cfg, "v2_layout", False)
        assert documents.read_source(original, "kfs") is None
    monkeypatch.setattr(documents.cfg, "mode", "live")

    def transport(_pdf, keys, *, operation):
        assert "disclosure" in keys
        return {
            "result": dict(raw, disclosure="500.00"),
            "annotations": {
                k: {
                    "confidence": 0.99,
                    "sources": [{"filename": "source.pdf", "page_num": 1}],
                }
                for k in raw
            },
            "usage": {
                "pages_total": 1,
                "pages_processed": 1,
                "pages_succeeded": 1,
                "pages_failed": 0,
            },
        }

    doc = documents.parse(
        original, "kfs", raw["loan"], "source", "actor", provider=transport
    )
    field = doc["fields"]["disclosure"]
    assert (doc["status"], field["local"], field["provider"], field["value"]) == (
        "review",
        "readable",
        "contradictory",
        None,
    )
    assert (
        disclosure({"kfs": dict(doc, id="source")}, raw["loan"])["state"] == "unknown"
    )


def test_only_corrected_fact_advances_and_cannot_establish_deduction(client):
    from conftest import drain, post

    path, row = investigated(client)
    original = row["data"]["docs"]
    assert (
        post(
            client,
            path + "/corrections",
            version=row["version"],
            kind="statement",
            field="premium",
            value="30000",
            reason="Reported by analyst",
        ).status_code
        == 200
    )
    assert (
        post(client, path + "/investigations", version=row["version"] + 1).status_code
        == 202
    )
    drain()
    data = client.get(path).json()["data"]
    assert not data.get("question")
    for kind, doc in data["docs"].items():
        for field, item in doc["fields"].items():
            prior = original[kind]["fields"][field]
            if (kind, field) == ("statement", "premium"):
                assert item["fact_revision"] == 2
                assert item["supersedes"] == prior
            else:
                assert item == prior


def test_purpose_in_staff_report_only(client):
    path, row = investigated(client)
    url = path + "/report?version=" + str(row["version"])
    assert "premium_deduction" in client.get(url).text
    assert (
        "premium_deduction" not in client.get(url, headers={"x-role": "borrower"}).text
    )


@pytest.mark.parametrize(
    "kind,key,value",
    [("schedule", "frequency", "Quarterly"), ("agreement", "amendment", "AMD-12")],
)
def test_unsupported_terms_escalate(client, tmp_path, monkeypatch, kind, key, value):
    from backend.packages.ai_gateway.schemas.documents import read_source
    from datasets.layout_v2 import write_bundle, write_record

    folder = tmp_path / "disputed"
    write_bundle(folder)
    path = folder / f"{kind}.pdf"
    raw, _ = read_source(path.read_bytes(), kind)
    raw[key] = value
    write_record(path, kind, raw)
    monkeypatch.setattr(routes, "root", tmp_path)
    _, row = investigated(client)
    assert row["data"]["docs"][kind]["fields"][key]["value"] == value
    assert row["data"]["result"]["review"] is None
    assert row["data"]["available_actions"] == ["review_task"]


def test_hosted_catalog_requires_read_only_mount(monkeypatch, tmp_path):
    import os
    from base64 import b64encode
    from types import SimpleNamespace

    from backend.packages.ai_gateway.schemas import intake
    from datasets.replacement import agreement

    file = agreement(tmp_path)
    encoded = b64encode(file.read_bytes()).decode()
    monkeypatch.setattr(intake.cfg, "origin", "https://demo.example")
    assert not intake.available(file.parent)
    assert intake.approved_bytes(encoded, file.parent)[1] is None
    monkeypatch.setattr(os, "statvfs", lambda _: SimpleNamespace(f_flag=os.ST_RDONLY))
    assert intake.available(file.parent)
    assert intake.approved_bytes(encoded, file.parent)[1] == "pdf"
