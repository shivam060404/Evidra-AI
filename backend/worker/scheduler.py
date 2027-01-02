"""Short, tenant-bound claim transactions. Never hold locks during provider I/O."""

import time

from sqlalchemy import case, func, select, text

from backend.api.app.core import durable
from backend.api.app.core.db import bind, cases, deadlines, dispatch, engine, jobs, org
from backend.api.app.core.ownership import eligible, job_owner
from backend.api.app.core.settings import cfg

LEASE = 60
MAX_RUNTIME = 240
RESERVE = 15


def routed():
    return eligible(cases) & (cases.c.engine_version == job_owner(jobs))


def active(j):
    return (
        (jobs.c.id == j.id)
        & (jobs.c.tenant == j.tenant)
        & (jobs.c.cid == j.cid)
        & (jobs.c.kind == j.kind)
        & (job_owner(jobs) == j.data.get("engine_version", "v1"))
        & select(cases.c.id)
        .where(cases.c.id == jobs.c.cid, cases.c.tenant == jobs.c.tenant, routed())
        .correlate(jobs)
        .exists()
        & (jobs.c.tries == j.tries + 1)
        & (jobs.c.status == "leased")
        & (jobs.c.until > time.time())
    )


def renew(j, deadline):
    with engine.begin() as c:
        bind(c, j.tenant)
        end = min(time.time() + LEASE, deadline)
        if end <= time.time():
            return False
        return c.execute(jobs.update().where(active(j)).values(until=end)).rowcount == 1


def candidates(c):
    # RLS also applies to dispatch history, so read it in each tenant's scope.
    if c.dialect.name == "sqlite":
        ready = (
            select(jobs.c.tenant)
            .where(
                jobs.c.status.in_(["pending", "leased"]), jobs.c.until <= time.time()
            )
            .union(
                select(deadlines.c.tenant).where(
                    deadlines.c.status == "active", deadlines.c.wake <= durable.now()
                )
            )
        )
        return list(
            c.scalars(
                select(org.c.id)
                .outerjoin(dispatch)
                .where(org.c.id.in_(ready))
                .order_by(dispatch.c.last_claim)
            )
        )
    order = []
    for t in c.scalars(select(org.c.id)).all():
        bind(c, t)
        ready = (
            select(jobs.c.tenant)
            .where(
                jobs.c.tenant == t,
                jobs.c.status.in_(["pending", "leased"]),
                jobs.c.until <= time.time(),
            )
            .union_all(
                select(deadlines.c.tenant).where(
                    deadlines.c.tenant == t,
                    deadlines.c.status == "active",
                    deadlines.c.wake <= durable.now(),
                )
            )
            .limit(1)
        )
        if not c.scalar(ready):
            continue
        order.append(
            (
                c.scalar(select(dispatch.c.last_claim).where(dispatch.c.tenant == t))
                or 0,
                t,
            )
        )
    return [t for _, t in sorted(order)]


def claim(c, t, now):
    q = jobs.c
    count = c.scalar(
        select(func.count())
        .select_from(jobs)
        .where(q.tenant == t, q.status == "leased", q.until > now)
    )
    if count >= cfg.tenant_concurrency:
        return None
    # Verification gets a bounded head start, so old intake cannot starve.
    rank = q.until - case((q.kind == "verify", 60), else_=0)
    job = (
        c.execute(
            select(jobs)
            .join(cases)
            .where(
                q.tenant == t,
                routed(),
                q.status.in_(["pending", "leased"]),
                q.until <= now,
            )
            .order_by(rank, q.until, q.id)
            .limit(1)
            .with_for_update(of=jobs, skip_locked=True)
        )
        .mappings()
        .first()
    )
    if not job:
        return None
    payload = dict(job.data)
    if job.status == "leased":
        payload["abandoned"] = payload.get("abandoned", 0) + 1
    claimed = c.execute(
        jobs.update()
        .where(q.id == job.id, q.tenant == t, q.tries == job.tries, q.until <= now)
        .values(status="leased", tries=job.tries + 1, until=now + LEASE, data=payload)
    )
    if claimed.rowcount:
        job.data.update(payload)
        return job
    return None


def schedule(timers=False):
    with engine.begin() as c:
        tenants = candidates(c)
        for t in tenants:
            bind(c, t)
            if c.dialect.name == "postgresql" and not c.scalar(
                text("SELECT pg_try_advisory_xact_lock(hashtext(:tenant))"),
                {"tenant": t},
            ):
                continue
            now = time.time()
            # Interleave verification and timers even under a large overdue backlog.
            verify_due = c.scalar(
                select(jobs.c.id)
                .join(cases)
                .where(
                    routed(),
                    jobs.c.tenant == t,
                    jobs.c.kind == "verify",
                    jobs.c.status.in_(["leased", "pending"]),
                    jobs.c.until <= now,
                )
                .limit(1)
            )
            alarm = timers and not verify_due and durable.advance(c, t)
            job = None if alarm else claim(c, t, now)
            if job or alarm:
                if not c.execute(
                    dispatch.update()
                    .where(dispatch.c.tenant == t)
                    .values(last_claim=now)
                ).rowcount:
                    c.execute(dispatch.insert().values(tenant=t, last_claim=now))
                return job or True
    return None
