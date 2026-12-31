"""Append-only V1 snapshot projection. No graph, provider or sandbox calls."""

import argparse
import json
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from ..core.db import (
    bind,
    engine,
    events,
    evidence_links,
    fact_versions,
    finding_revisions,
    org,
    projections,
    snapshots,
)


def scope(snap):
    return {"tenant": snap.tenant, "cid": snap.cid, "snapshot": snap.id}


def records(c, snap):
    """Preserve null fields, source lineage and V1 relations without inferring purpose."""
    key = scope(snap)
    data = snap.data
    result = data["result"]
    event = (
        c.execute(
            select(events).where(
                events.c.tenant == snap.tenant,
                events.c.cid == snap.cid,
                events.c.version == snap.version,
            )
        )
        .mappings()
        .one_or_none()
        or {}
    )
    header = {
        **key,
        "revision": snap.version,
        "event_id": event.get("request"),
        "actor": event.get("actor"),
        "reason": event.get("transition"),
        "at": event.get("at"),
        "currency": result.get("currency"),
        "review": Decimal(result["review"])
        if result.get("review") is not None
        else None,
    }
    facts = []
    for kind, doc in data["docs"].items():
        for field, item in doc.get("fields", {}).items():
            money = field in {"principal", "credit", "premium", "fee"}
            amount = item.get("value") if money else None
            facts.append(
                {
                    **key,
                    "fact": item["id"],
                    "document": doc["id"],
                    "kind": kind,
                    "field": field,
                    "source_version": item.get("version"),
                    "page": item.get("page"),
                    "origin": item.get("origin"),
                    "value": item.get("value"),
                    "amount": Decimal(amount) if amount is not None else None,
                    "currency": doc["fields"].get("currency", {}).get("value")
                    if money
                    else None,
                    "actor": item.get("actor"),
                    "reason": item.get("reason"),
                    "supersedes": (item.get("supersedes") or {}).get("id"),
                }
            )
    findings = [
        {**key, "finding": name, "position": i, "reason": result.get("reason")}
        for i, name in enumerate(result["findings"])
    ]
    links = [
        {
            **key,
            "finding": link["name"],
            "relation": link["relation"],
            "fact": fact,
            "position": i,
        }
        for link in result.get("links", [])
        if link["name"] in result["findings"]
        for i, fact in enumerate(link["facts"])
    ]
    return {
        projections: [header],
        fact_versions: facts,
        finding_revisions: findings,
        evidence_links: links,
    }


def compare(c, snap):
    for table, expected in records(c, snap).items():
        rows = c.execute(select(table).filter_by(**scope(snap))).mappings().all()

        def index(items, table=table):
            return {
                tuple(row[col.name] for col in table.primary_key): dict(row)
                for row in items
            }

        if len(rows) != len(expected) or index(rows) != index(expected):
            return False
    return True


def project(c, snap):
    """The header and all children commit together in the caller's transaction."""
    values = records(c, snap)
    insert = pg_insert if c.dialect.name == "postgresql" else sqlite_insert
    claimed = c.execute(
        insert(projections)
        .values(**values.pop(projections)[0])
        .on_conflict_do_nothing()
        .returning(projections.c.snapshot)
    ).scalar_one_or_none()
    if claimed is not None:
        for table, rows in values.items():
            if rows:
                c.execute(table.insert(), rows)
    if not compare(c, snap):
        raise ValueError("Snapshot projection diverged")
    return claimed is not None


def backfill(tenant, *, limit=None):
    """One transaction per snapshot. A restart scans only missing headers."""
    pending = (
        select(snapshots)
        .where(
            snapshots.c.tenant == tenant,
            ~select(projections.c.snapshot)
            .where(
                projections.c.tenant == snapshots.c.tenant,
                projections.c.cid == snapshots.c.cid,
                projections.c.snapshot == snapshots.c.id,
            )
            .exists(),
        )
        .order_by(snapshots.c.cid, snapshots.c.version, snapshots.c.id)
        .limit(1)
    )
    count = 0
    while limit is None or count < limit:
        with engine.begin() as c:
            bind(c, tenant)
            snap = c.execute(pending).mappings().first()
            if snap is None:
                break
            count += int(project(c, snap))
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, help="Maximum snapshots across tenants")
    args = parser.parse_args()
    with engine.connect() as conn:
        tenants = conn.scalars(select(org.c.id).order_by(org.c.id)).all()
    total = 0
    for tenant_id in tenants:
        remaining = None if args.limit is None else args.limit - total
        total += backfill(tenant_id, limit=remaining)
    print(json.dumps({"projected": total}))
