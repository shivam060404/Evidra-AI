import json
import logging
import time
from contextlib import contextmanager

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from backend.api.app.core.db import (
    bind,
    demo_revocations,
    engine,
    members,
    org,
)

from ..auth.identity import digest, identity
from .commands import assigned_case, execute_command
from .settings import cfg
from .telemetry import trace_id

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
    c, t, a, _role, _req = ctx
    row = assigned_case(c, t, a, cid, lock=lock)
    if not row:
        log.warning(json.dumps({"event": "access_denied", "trace_id": trace_id.get()}))
        raise HTTPException(404, "Case unavailable")
    return dict(row)


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Edit(Body):
    version: int = Field(ge=1)


def write(ctx, cid, body, roles, handler):
    c, tenant, actor, role, req = ctx
    return execute_command(
        c,
        tenant=tenant,
        actor=actor,
        role=role,
        cid=cid,
        body=body,
        roles=roles,
        handler=handler,
        key=req.headers.get("idempotency-key", ""),
        path=req.url.path,
    )


# Detached routes use short authentication scopes on both sides of external I/O.

session = contextmanager(auth)
