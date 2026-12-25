"""Operator-only command for synthetic pilot workspaces. No HTTP provisioning."""

import json
import os
import secrets
import time
from pathlib import Path

from ..core.db import bind, engine, members, org, select, sessions, uid
from ..core.settings import cfg
from .identity import digest


def provision(c, tenant=None):
    if cfg.access_mode != "private":
        raise ValueError("Set ACCESS_MODE=private")
    if tenant is None:
        tenant = uid()
        c.execute(
            org.insert().values(
                id=tenant,
                name="Aster Bank",
                session=None,
                expires=time.time() + 30 * 86400,
            )
        )
        bind(c, tenant)
        for role in ("analyst", "borrower", "reviewer"):
            c.execute(members.insert().values(id=uid(), tenant=tenant, role=role))
    else:
        bind(c, tenant)
        if not c.scalar(
            select(org.c.id).where(
                org.c.id == tenant, org.c.session.is_(None), org.c.expires > time.time()
            )
        ):
            raise ValueError("Unknown or expired private tenant")
        c.execute(
            sessions.update().where(sessions.c.org_id == tenant).values(state="revoked")
        )
    invites = {}
    for actor in c.execute(select(members).where(members.c.tenant == tenant)):
        token = secrets.token_urlsafe(32)
        c.execute(
            sessions.insert().values(
                id=uid(),
                org_id=tenant,
                actor=actor.id,
                token_hash=digest(token),
                state="issued",
                expires=time.time() + 1800,
            )
        )
        invites[actor.role] = token
    return {"workspace": tenant, "invites": invites}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--rotate", help="Revoke all sessions and reissue invitations for a workspace"
    )
    args = parser.parse_args()
    with engine.begin() as c:
        issued = provision(c, args.rotate)
        filename = Path(".data") / f"invites-{uid()}.json"
        with os.fdopen(
            os.open(filename, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
        ) as out:
            json.dump(issued, out, indent=2)
    print(f"Private one-time invitations saved to {filename}. Expires in 30 minutes.")
