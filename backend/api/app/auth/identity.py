import hashlib
import time

from sqlalchemy import select

from ..core.db import bind, members, org, sessions


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def identity(c, token):
    if not token:
        return None
    grant = (
        c.execute(
            select(sessions).where(
                sessions.c.state == "active",
                sessions.c.token_hash == digest(token),
                sessions.c.expires > time.time(),
            )
        )
        .mappings()
        .first()
    )
    if not grant:
        return None
    bind(c, grant.org_id)
    return (
        c.execute(
            select(members.c.tenant, members.c.id, members.c.role, org.c.name)
            .join(org)
            .where(
                members.c.tenant == grant.org_id,
                members.c.id == grant.actor,
                org.c.expires > time.time(),
            )
        )
        .mappings()
        .first()
    )
