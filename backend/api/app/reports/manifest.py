"""Freeze stable evidence independently of subsequent case transitions."""

import json
from hashlib import sha256

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from ..core.db import report_parts


def fingerprint(data):
    return sha256(
        json.dumps(data, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def freeze(c, row):
    d = row["data"]
    parts = []
    rest = {k: v for k, v in d.items() if k not in ("checkpoint", "new_internal")}
    for keys in (
        ("docs", "document_history"),
        ("result", "rules", "rule_release", "suggestion", "scope"),
    ):
        data = {k: rest.pop(k) for k in keys if k in rest}
        if not data:
            continue
        digest = fingerprint(data)
        parts.append(digest)
        insert = pg_insert if c.dialect.name == "postgresql" else sqlite_insert
        c.execute(
            insert(report_parts)
            .values(tenant=row["tenant"], cid=row["id"], digest=digest, data=data)
            .on_conflict_do_nothing()
        )
    return {"manifest": 1, "parts": parts, "state": {"status": row["status"], **rest}}


def restore(c, tenant, cid, record):
    if "manifest" not in record:
        return record
    if record["manifest"] != 1:
        raise HTTPException(409, "Unsupported report format")
    values = dict(record["state"])
    parts = dict(
        c.execute(
            select(report_parts.c.digest, report_parts.c.data).where(
                report_parts.c.tenant == tenant,
                report_parts.c.cid == cid,
                report_parts.c.digest.in_(record["parts"]),
            )
        ).all()
    )
    for key in record["parts"]:
        if (
            key not in parts
            or fingerprint(parts[key]) != key
            or values.keys() & parts[key].keys()
        ):
            raise HTTPException(409, "Incomplete report evidence")
        values.update(parts[key])
    return values
