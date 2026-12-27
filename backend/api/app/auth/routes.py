import secrets
import time

from fastapi import HTTPException, Request, Response
from pydantic import SecretStr
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from ..core.db import (
    bind,
    demo_revocations,
    engine,
    members,
    org,
    select,
    sessions,
    uid,
)
from ..core.http import Body, api, digest
from ..core.settings import cfg
from .identity import identity


class SignIn(Body):
    invitation: SecretStr


def private_session(c, token):
    who = identity(c, token)
    return dict(
        private=True,
        mode=cfg.mode,
        role=who.role if who else None,
        tenants=[who.name] if who else [],
    )


@api.post("/session/login")
def login(body: SignIn, res: Response):
    if cfg.access_mode != "private":
        raise HTTPException(404)
    token = secrets.token_urlsafe(32)
    with engine.begin() as c:
        claimed = c.execute(
            sessions.update()
            .where(
                sessions.c.token_hash == digest(body.invitation.get_secret_value()),
                sessions.c.state == "issued",
                sessions.c.expires > time.time(),
            )
            .values(
                token_hash=digest(token), state="active", expires=time.time() + 28800
            )
        )
        if claimed.rowcount != 1:
            raise HTTPException(401, "Invalid or expired invitation")
        result = private_session(c, token)
        if not result["role"]:
            raise HTTPException(401, "Workspace expired")
    res.set_cookie(
        "fs",
        token,
        max_age=28800,
        httponly=True,
        samesite="strict",
        secure=cfg.origin.startswith("https"),
    )
    return result


@api.post("/session/logout")
def logout(req: Request, res: Response):
    with engine.begin() as c:
        c.execute(
            sessions.update()
            .where(
                sessions.c.token_hash == digest(req.cookies.get("fs", "")),
                sessions.c.state == "active",
            )
            .values(state="revoked")
        )
    res.delete_cookie("fs")
    return {"signed_out": True}


@api.post("/session")
def session(req: Request, res: Response, reset: bool = False):
    token = req.cookies.get("fs", "")
    with engine.begin() as c:
        if cfg.access_mode == "private":
            if reset:
                raise HTTPException(
                    403, "Private workspaces cannot be reset from the browser"
                )
            return private_session(c, token)
        rows = (
            c.execute(
                select(org)
                .where(
                    org.c.session == digest(token),
                    org.c.expires > time.time(),
                    ~select(demo_revocations.c.digest)
                    .where(demo_revocations.c.digest == org.c.session)
                    .exists(),
                )
                .order_by(org.c.name)
            )
            .mappings()
            .all()
        )
        if rows and not reset:
            return dict(tenants=[r.name for r in rows], mode=cfg.mode)
        if rows:
            insert = pg_insert if c.dialect.name == "postgresql" else sqlite_insert
            c.execute(
                insert(demo_revocations)
                .values(digest=digest(token), expires=max(row.expires for row in rows))
                .on_conflict_do_nothing()
            )
        token = secrets.token_urlsafe(32)
        names = ["Aster Bank", "Nila Bank"]
        for name in names:
            t = uid()
            c.execute(
                org.insert().values(
                    id=t, name=name, session=digest(token), expires=time.time() + 86400
                )
            )
            bind(c, t)
            for role in ("analyst", "borrower", "reviewer"):
                c.execute(members.insert().values(id=uid(), tenant=t, role=role))
    res.set_cookie(
        "fs",
        token,
        max_age=86400,
        httponly=True,
        samesite="strict",
        secure=cfg.origin.startswith("https"),
    )
    return dict(tenants=names, mode=cfg.mode)
