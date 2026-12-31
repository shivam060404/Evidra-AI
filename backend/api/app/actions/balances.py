"""A reservation remains frozen until verified or definitively unsubmitted."""

import json
from decimal import Decimal as D

from sqlalchemy import select, text

from ..core.db import allocations, settlements


def component(row):
    d = row["data"]
    return json.dumps(
        [d["loan"], d["docs"]["statement"]["fields"]["transaction"]["value"], "fee"],
        separators=(",", ":"),
    )


def paid(d):
    return sum(
        (
            D(a["payload"]["amount"])
            for a in d["actions"]
            if a["status"] == "verified" and a["payload"]["kind"] == "adjustment"
        ),
        D(0),
    )


def remaining(c, row, *, exclude=None, lock=False):
    d = row["data"]
    cap = d["result"].get("remedy")
    if not cap or d.get("dispositions", {}).get("fee"):
        return D(0)
    key = component(row)
    if lock and c.dialect.name == "postgresql":
        c.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"),
            {"key": row["tenant"] + key},
        )
    query = (
        select(
            allocations.c.operation,
            allocations.c.cid,
            allocations.c.amount,
            settlements.c.status,
        )
        .select_from(allocations.outerjoin(settlements))
        .where(allocations.c.tenant == row["tenant"], allocations.c.component == key)
    )
    used = D(0)
    for op, cid, amount, status in c.execute(query):
        if status == "released" or op == exclude:
            continue
        # A second case cannot claim or reconcile another case's receipt.
        if status is None or cid != row["id"]:
            return D(0)
        used += amount
    if used != paid(d):
        return D(0)
    return max(D(0), D(cap) - used)


def reserve(c, row, p):
    c.execute(
        allocations.insert().values(
            tenant=row["tenant"],
            cid=row["id"],
            snapshot=p["snapshot"],
            operation=p["key"],
            component=component(row),
            finding="fee",
            amount=D(p["amount"]),
        )
    )


def reserved(c, row, p):
    return c.scalar(
        select(allocations.c.amount)
        .select_from(allocations.outerjoin(settlements))
        .where(
            allocations.c.tenant == row["tenant"],
            allocations.c.cid == row["id"],
            allocations.c.operation == p["key"],
            allocations.c.finding == "fee",
            allocations.c.snapshot == p["snapshot"],
            allocations.c.component == component(row),
            settlements.c.status.is_(None),
        )
    ) == D(p["amount"])


def settle(c, row, p, status):
    if p.get("allocations") and reserved(c, row, p):
        c.execute(
            settlements.insert().values(
                tenant=row["tenant"],
                cid=row["id"],
                operation=p["key"],
                finding="fee",
                status=status,
            )
        )
