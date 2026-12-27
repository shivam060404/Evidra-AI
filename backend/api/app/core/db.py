import time
import uuid

from sqlalchemy import (
    JSON,
    Float,
    MetaData,
    Numeric,
    Table,
    create_engine,
    select,
    text,
)
from sqlalchemy import Column as C
from sqlalchemy import ForeignKeyConstraint as FK
from sqlalchemy import Integer as I
from sqlalchemy import String as S
from sqlalchemy import UniqueConstraint as U

from backend.api.app.core.settings import cfg

engine = create_engine(cfg.database_url, pool_pre_ping=True, hide_parameters=True)
meta = MetaData()


def uid():
    return uuid.uuid4().hex


def key():
    return C("id", S, primary_key=True)


def tenant():
    return C("tenant", S, nullable=False)


def data():
    return C("data", JSON, nullable=False)


org = Table(
    "organizations",
    meta,
    key(),
    C("session", S, index=True),
    C("name", S),
    C("expires", Float),
)
members = Table(
    "memberships",
    meta,
    key(),
    tenant(),
    C("role", S),
    U("tenant", "id"),
    FK(["tenant"], ["organizations.id"]),
)
cases = Table(
    "cases",
    meta,
    key(),
    tenant(),
    C("version", I),
    C("status", S),
    data(),
    U("tenant", "id"),
    FK(["tenant"], ["organizations.id"]),
)


def scoped(name, *cols):
    return Table(
        name,
        meta,
        tenant(),
        C("cid", S, nullable=False),
        *cols,
        FK(["tenant", "cid"], ["cases.tenant", "cases.id"]),
    )


participants = scoped(
    "participants",
    C("actor", S),
    FK(["tenant", "actor"], ["memberships.tenant", "memberships.id"]),
    U("tenant", "cid", "actor"),
)
events = scoped(
    "audit_events",
    C("seq", I, primary_key=True),
    C("at", Float),
    C("actor", S),
    C("version", I),
    C("transition", S),
    C("request", S),
    data(),
)
commands = scoped(
    "commands",
    C("actor", S),
    C("token", S),
    C("digest", S),
    data(),
    U("tenant", "actor", "token"),
)
jobs = scoped(
    "outbox_jobs",
    key(),
    C("kind", S),
    C("status", S),
    C("until", Float),
    C("tries", I),
    data(),
)


def bind(c, t):
    if c.dialect.name == "postgresql":
        c.execute(text("select set_config('app.tenant',:t,true)"), {"t": t})


def enqueue(c, row, kind, **payload):
    job = uid()
    c.execute(
        jobs.insert().values(
            id=job,
            tenant=row["tenant"],
            cid=row["id"],
            kind=kind,
            status="pending",
            until=0,
            tries=0,
            data=payload,
        )
    )
    return job


def save(c, row, actor, label, request=None, **refs):
    v = row["version"]
    row["version"] = v + 1
    where = (
        (cases.c.tenant == row["tenant"])
        & (cases.c.id == row["id"])
        & (cases.c.version == v)
    )
    if c.execute(cases.update().where(where).values(**row)).rowcount != 1:
        from fastapi import HTTPException

        raise HTTPException(409, "Concurrent modification")
    if row["data"].get("snapshot"):
        c.execute(
            reports.insert().values(
                tenant=row["tenant"],
                cid=row["id"],
                version=v + 1,
                id=uid(),
                data=dict(
                    status=row["status"],
                    **{k: val for k, val in row["data"].items() if k != "checkpoint"},
                ),
            )
        )
    c.execute(
        events.insert().values(
            tenant=row["tenant"],
            cid=row["id"],
            actor=actor,
            at=time.time(),
            version=v + 1,
            transition=label,
            request=request or uid(),
            data=dict(prior=v, status=row["status"], **refs),
        )
    )


def fetch(c, table, t, cid):
    return (
        c.execute(select(table).where(table.c.tenant == t, table.c.cid == cid))
        .mappings()
        .all()
    )


documents = scoped(
    "documents",
    key(),
    C("checksum", S),
    C("kind", S),
    C("actor", S),
    data(),
    U("tenant", "cid", "checksum"),
)
snapshots = scoped("snapshots", key(), C("version", I), data())

ledger = scoped(
    "sandbox_transactions",
    key(),
    C("operation", S, unique=True),
    C("amount", Numeric(16, 2)),
    C("currency", S),
    C("loan", S),
)
operations = scoped("sandbox_operations", key(), data())
approvals = scoped("approvals", key(), data())
verifications = scoped("verifications", key(), data())
reports = scoped(
    "reports", key(), C("version", I), data(), U("tenant", "cid", "version")
)

# Pre-authentication lookup by high-entropy credential digest only. No case data.
sessions = Table(
    "pilot_sessions",
    meta,
    key(),
    C("org_id", S, nullable=False),
    C("actor", S, nullable=False),
    C("token_hash", S, unique=True, nullable=False),
    C("state", S, nullable=False),
    C("expires", Float, nullable=False),
    FK(["org_id", "actor"], ["memberships.tenant", "memberships.id"]),
)
budgets = Table(
    "daily_pages", meta, C("day", S, primary_key=True), C("reserved", I, nullable=False)
)


provider_requests = Table(
    "daily_provider_requests",
    meta,
    C("day", S, primary_key=True),
    C("reserved", I, nullable=False),
)


http_windows = Table(
    "http_windows",
    meta,
    C("category", S, primary_key=True),
    C("window", I, nullable=False),
    C("requests", I, nullable=False),
)


demo_revocations = Table(
    "demo_revocations",
    meta,
    C("digest", S, primary_key=True),
    C("expires", Float, nullable=False),
)
