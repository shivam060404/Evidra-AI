"""One transactional admission path for authenticated case commands."""

import json

from fastapi import HTTPException
from sqlalchemy import select, text

from ..auth.identity import digest
from .db import cases, commands, members, participants
from .settings import cfg


def assigned_case(c, tenant, actor, cid, *, lock=False):
    query = (
        select(cases)
        .join(participants)
        .where(
            cases.c.tenant == tenant, cases.c.id == cid, participants.c.actor == actor
        )
    )
    if lock:
        query = query.with_for_update(of=cases)
    return c.execute(query).mappings().first()


def execute_command(c, *, tenant, actor, role, cid, body, roles, handler, key, path):
    if role not in roles or not c.scalar(
        select(members.c.id).where(
            members.c.tenant == tenant, members.c.id == actor, members.c.role == role
        )
    ):
        raise HTTPException(403, "Role not permitted")
    if not key.strip() or len(key) > 128:
        raise HTTPException(422, "Idempotency-Key required")
    if c.dialect.name == "postgresql":
        # The uniqueness constraint spans all cases owned by this actor.
        c.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"),
            {"key": f"{tenant}:{actor}:{key}"},
        )
    prior = (
        c.execute(
            select(commands).where(
                commands.c.tenant == tenant,
                commands.c.actor == actor,
                commands.c.token == key,
            )
        )
        .mappings()
        .first()
    )
    target = cid if cid is not None else (prior.cid if prior else None)
    row = None
    if target is not None:
        assigned = assigned_case(c, tenant, actor, target, lock=True)
        if not assigned:
            raise HTTPException(404, "Case unavailable")
        row = dict(assigned)
        if (
            row["engine_version"] != "v1"
            or row["data"].get("mode", "replay") != cfg.mode
        ):
            raise HTTPException(
                409, "Case requires its original engine and provider mode"
            )
    canonical = json.dumps(
        body.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    )
    fingerprint = digest(path + canonical)
    if prior:
        if prior.cid != target or prior.digest not in (
            fingerprint,
            digest(path + body.model_dump_json()),
        ):
            raise HTTPException(409, "Key reused")
        return prior.data
    if row and body.version != row["version"]:
        raise HTTPException(409, "Refresh stale case")
    result = handler(c, row, actor)
    if cid is not None and result["id"] != cid:
        raise RuntimeError("Command result does not belong to its case")
    c.execute(
        commands.insert().values(
            tenant=tenant,
            cid=result["id"],
            token=key,
            actor=actor,
            digest=fingerprint,
            data=result,
        )
    )
    return result
