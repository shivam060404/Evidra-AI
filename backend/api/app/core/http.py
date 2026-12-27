import json
import logging
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from backend.api.app.core.db import (
    bind,
    cases,
    commands,
    demo_revocations,
    engine,
    members,
    org,
    participants,
    uid,
)

from ..auth.identity import digest, identity
from .settings import cfg

api = APIRouter(prefix="/api/v1")
log = logging.getLogger("evidra-ai")


def auth(req: Request):
    with engine.begin() as c:
        if cfg.access_mode == "private":
            principal = identity(c, req.cookies.get("fs"))
            if not principal:
                raise HTTPException(401, "Sign in with a workspace invitation")
            if (
                req.headers.get("x-role", principal.role) != principal.role
                or req.headers.get("x-bank", principal.name) != principal.name
            ):
                raise HTTPException(403, "This session is bound to another identity")
            yield c, principal.tenant, principal.id, principal.role, req
            return
        t = c.scalar(
            select(org.c.id).where(
                org.c.session == digest(req.cookies.get("fs", "")),
                org.c.name == req.headers.get("x-bank"),
                org.c.expires > time.time(),
                ~select(demo_revocations.c.digest)
                .where(demo_revocations.c.digest == org.c.session)
                .exists(),
            )
        )
        if not t:
            raise HTTPException(401, "Start a new demo session")
        bind(c, t)
        role = req.headers.get("x-role")
        a = c.scalar(
            select(members.c.id).where(members.c.tenant == t, members.c.role == role)
        )
        if not a:
            raise HTTPException(403)
        yield c, t, a, role, req


def access(ctx, cid, lock=False):
    c, t, a, role, req = ctx
    q = (
        select(cases)
        .join(participants)
        .where(cases.c.tenant == t, cases.c.id == cid, participants.c.actor == a)
    )
    row = c.execute(q.with_for_update(of=cases) if lock else q).mappings().first()
    if not row:
        log.warning(
            json.dumps(dict(event="access_denied", actor=a, tenant=t, request=uid()))
        )
        raise HTTPException(404, "Case unavailable")
    return dict(row)


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Edit(Body):
    version: int = Field(ge=1)


def write(ctx, cid, body, roles, handler):
    c, t, a, role, req = ctx
    if role not in roles:
        raise HTTPException(403, "Role not permitted")
    k = req.headers.get("idempotency-key", "")
    if not 1 <= len(k) <= 128:
        raise HTTPException(422, "Idempotency-Key required")
    h = digest(req.url.path + body.model_dump_json())
    row = access(ctx, cid, True) if cid else None
    if row and row["data"].get("mode", cfg.mode) != cfg.mode:
        raise HTTPException(409, "Case is read-only in a different provider mode")
    if not cid and c.dialect.name == "postgresql":
        # Creation has no case row to lock. Serialize retries for this actor.
        from sqlalchemy import text

        c.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"),
            {"key": f"{t}:{a}:{k}"},
        )
    prior = (
        c.execute(
            select(commands).where(
                commands.c.tenant == t, commands.c.actor == a, commands.c.token == k
            )
        )
        .mappings()
        .first()
    )
    if prior:
        if prior.digest != h:
            raise HTTPException(409, "Key reused")
        return prior.data
    if row and body.version != row["version"]:
        raise HTTPException(409, "Refresh stale case")
    result = handler(c, row, a)
    c.execute(
        commands.insert().values(
            tenant=t, cid=result["id"], token=k, actor=a, digest=h, data=result
        )
    )
    return result
