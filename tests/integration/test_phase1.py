from conftest import answer, investigated, post
from sqlalchemy import func, select

from backend.api.app.core import db
from backend.api.app.core.settings import cfg


def test_engine_and_shadow_read(client, monkeypatch):
    monkeypatch.setattr(cfg, "v2_shadow", True)
    path, row = investigated(client)
    assert row["engine_version"] == "v1"
    with db.engine.begin() as c:
        snap = (
            c.execute(select(db.snapshots).where(db.snapshots.c.cid == row["id"]))
            .mappings()
            .one()
        )
        from backend.api.app.evidence.projection import compare, project

        assert compare(c, snap)
        assert not project(c, snap)
        assert len(db.fetch(c, db.fact_versions, row["tenant"], row["id"])) == 34
        assert len(db.fetch(c, db.finding_revisions, row["tenant"], row["id"])) == 2
        assert len(db.fetch(c, db.evidence_links, row["tenant"], row["id"])) == 5
    url = path + "/projection-status"
    assert client.get(url).json()["matched"]
    assert client.get(url, headers={"x-role": "borrower"}).status_code == 404
    assert client.get(url, headers={"x-bank": "Nila Bank"}).status_code == 404
    reply = answer(client, path, row)
    assert reply["data"]["snapshot"] != row["data"]["snapshot"]
    with db.engine.begin() as c:
        assert len(db.fetch(c, db.projections, row["tenant"], row["id"])) == 2
        assert compare(c, snap)
    assert not reply["data"]["actions"]


def test_backfill_preserves_reports(client, monkeypatch):
    from backend.api.app.evidence.projection import backfill, compare

    monkeypatch.setattr(cfg, "v2_shadow", False)
    path, row = investigated(client)
    answer(client, path, row)
    url = path + "/report?version=" + str(row["version"])
    original = client.get(url)
    assert original.status_code == 200
    tenant = row["tenant"]
    assert backfill(tenant, limit=1) == 1
    assert backfill(tenant) == 1
    assert backfill(tenant) == 0
    assert client.get(url).content == original.content
    with db.engine.begin() as c:
        for snap in db.fetch(c, db.snapshots, tenant, row["id"]):
            assert compare(c, snap)
        assert (
            c.scalar(
                select(func.count())
                .select_from(db.ledger)
                .where(db.ledger.c.cid == row["id"])
            )
            == 1
        )


def test_unsupported_engine_cannot_write(client):
    path, row = investigated(client, "clean")
    with db.engine.begin() as c:
        c.execute(
            db.cases.update()
            .where(db.cases.c.id == row["id"])
            .values(engine_version="v2")
        )
    assert (
        post(
            client,
            path + "/corrections",
            kind="kfs",
            field="fee",
            value="11000",
            reason="Check amount",
            version=row["version"],
        ).status_code
        == 409
    )
    assert client.get(path).json()["version"] == row["version"]


def test_reused_creation_key_rechecks_participation(client):
    headers = {"Idempotency-Key": db.uid()}
    created = client.post("cases", headers=headers, json={}).json()
    with db.engine.begin() as c:
        c.execute(
            db.participants.delete().where(db.participants.c.cid == created["id"])
        )
    assert client.post("cases", headers=headers, json={}).status_code == 404


def test_shadow_abstains_on_unreadable_amount(client, monkeypatch):
    monkeypatch.setattr(cfg, "v2_shadow", True)
    path, row = investigated(client, "ambiguous")
    with db.engine.begin() as c:
        field = (
            c.execute(
                select(db.fact_versions).filter_by(
                    tenant=row["tenant"],
                    cid=row["id"],
                    kind="statement",
                    field="credit",
                )
            )
            .mappings()
            .one()
        )
        assert field.value is None and field.amount is None
        assert field.currency == "INR"
        assert db.fetch(c, db.projections, row["tenant"], row["id"])[0].review is None
    assert client.get(path + "/projection-status").json()["matched"]


def test_shadow_failure_rolls_back_only_shadow(client, monkeypatch):
    from backend.api.app.evidence import projection

    monkeypatch.setattr(cfg, "v2_shadow", True)
    with monkeypatch.context() as fail:
        fail.setattr(projection, "compare", lambda *_: False)
        path, row = investigated(client)
    assert row["status"] == "AwaitingEvidence"
    assert client.get(path + "/projection-status").json()["matched"] is False
    with db.engine.begin() as c:
        for table in (
            db.projections,
            db.fact_versions,
            db.finding_revisions,
            db.evidence_links,
        ):
            assert not db.fetch(c, table, row["tenant"], row["id"])
    assert projection.backfill(row["tenant"]) == 1
    assert client.get(path + "/projection-status").json()["matched"]


def test_correction_retires_projection_without_erasing_history(client, monkeypatch):
    from conftest import drain

    monkeypatch.setattr(cfg, "v2_shadow", True)
    path, row = investigated(client)
    url = path + "/projection-status"
    assert (
        post(
            client,
            path + "/corrections",
            kind="kfs",
            field="fee",
            value="11000",
            reason="Synthetic correction",
            version=row["version"],
        ).status_code
        == 200
    )
    assert client.get(url).status_code == 409
    assert (
        post(client, path + "/investigations", version=row["version"] + 1).status_code
        == 202
    )
    drain()
    assert client.get(url).json()["matched"]
    with db.engine.begin() as c:
        fields = (
            c.execute(
                select(db.fact_versions).filter_by(
                    tenant=row["tenant"], cid=row["id"], kind="kfs", field="fee"
                )
            )
            .mappings()
            .all()
        )
        assert len(fields) == 2
        old, new = sorted(fields, key=lambda item: item.amount)
        assert new.supersedes == old.fact
        assert new.origin == "reported" and new.reason == "Synthetic correction"
        assert new.amount == 11000 and old.amount == 10000


def test_shadow_rejects_document_from_same_tenant_other_case(client, monkeypatch):
    import pytest
    from sqlalchemy.exc import IntegrityError

    monkeypatch.setattr(cfg, "v2_shadow", True)
    _, first = investigated(client)
    _, other = investigated(client, "clean")
    assert first["tenant"] == other["tenant"]
    with db.engine.begin() as c:
        sample = db.fetch(c, db.fact_versions, first["tenant"], first["id"])[0]
        foreign = other["data"]["docs"]["statement"]["id"]
        with pytest.raises(IntegrityError), c.begin_nested():
            c.execute(
                db.fact_versions.insert().values(
                    **dict(sample, field="extra", fact="extra", document=foreign)
                )
            )
