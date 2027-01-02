import time
import uuid

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Float,
    Index,
    MetaData,
    Numeric,
    PrimaryKeyConstraint,
    Table,
    create_engine,
    event,
    select,
    text,
)
from sqlalchemy import Column as C
from sqlalchemy import ForeignKeyConstraint as FK
from sqlalchemy import Integer as I
from sqlalchemy import String as S
from sqlalchemy import UniqueConstraint as U

from backend.api.app.core.settings import cfg

from .ownership import supported
from .telemetry import trace_id

engine = create_engine(cfg.database_url, pool_pre_ping=True, hide_parameters=True)
if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def enable_sqlite_constraints(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")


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
    C(
        "engine_version",
        S,
        CheckConstraint("engine_version IN ('v1', 'v2')"),
        nullable=False,
        server_default="v1",
    ),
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
    for field in ("in_flight", "abandoned", "external_state"):
        payload.pop(field, None)
    if (
        not supported(row)
        or payload.get("engine_version", row["engine_version"]) != row["engine_version"]
    ):
        raise ValueError("Job ownership mismatch")
    payload["engine_version"] = row["engine_version"]
    job = uid()
    payload.update(trace_id=trace_id.get() or uid(), enqueued_at=time.time())
    c.execute(
        jobs.insert().values(
            id=job,
            tenant=row["tenant"],
            cid=row["id"],
            kind=kind,
            status="pending",
            until=payload["enqueued_at"],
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
    # Engine transitions require an explicit migration, never a workflow save.
    where &= (cases.c.engine_version == row["engine_version"]) & supported(row)
    values = {key: row[key] for key in ("data", "status", "version")}
    if c.execute(cases.update().where(where).values(**values)).rowcount != 1:
        from fastapi import HTTPException

        raise HTTPException(409, "Concurrent modification")
    from .durable import sync

    sync(c, row)
    if row["data"].get("snapshot"):
        from ..reports.manifest import freeze

        c.execute(
            reports.insert().values(
                tenant=row["tenant"],
                cid=row["id"],
                version=v + 1,
                id=uid(),
                data=freeze(c, row),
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

# Immutable, case-scoped shadow records. No execution authority.
document_scope = Index(
    "ux_documents_scope",
    documents.c.tenant,
    documents.c.cid,
    documents.c.id,
    unique=True,
)
snapshot_scope = Index(
    "ux_snapshots_scope",
    snapshots.c.tenant,
    snapshots.c.cid,
    snapshots.c.id,
    unique=True,
)
scope = ("tenant", "cid", "snapshot")


def reference(table, *keys):
    columns = (*scope, *keys)
    return FK(columns, [f"{table}.{name}" for name in columns])


projections = scoped(
    "snapshot_projections",
    C("snapshot", S, nullable=False),
    C("revision", I, nullable=False),
    C("event_id", S),
    C("actor", S),
    C("reason", S),
    C("at", Float),
    C("currency", S),
    C("review", Numeric(20, 2)),
    PrimaryKeyConstraint(*scope),
    FK(scope, ["snapshots.tenant", "snapshots.cid", "snapshots.id"]),
)
fact_versions = scoped(
    "fact_versions",
    C("snapshot", S, nullable=False),
    C("fact", S, nullable=False),
    C("document", S, nullable=False),
    C("source_version", I),
    C("kind", S, nullable=False),
    C("field", S, nullable=False),
    C("page", I),
    C("value", JSON),
    C("amount", Numeric(20, 2)),
    C("currency", S),
    C("origin", S),
    C("actor", S),
    C("reason", S),
    C("supersedes", S),
    PrimaryKeyConstraint(*scope, "fact"),
    U(*scope, "kind", "field"),
    reference("snapshot_projections"),
    FK(
        ["tenant", "cid", "document"],
        ["documents.tenant", "documents.cid", "documents.id"],
    ),
)
finding_revisions = scoped(
    "finding_revisions",
    C("snapshot", S, nullable=False),
    C("finding", S, nullable=False),
    C("position", I, nullable=False),
    C("reason", S),
    PrimaryKeyConstraint(*scope, "finding"),
    reference("snapshot_projections"),
)
evidence_links = scoped(
    "evidence_links",
    C("snapshot", S, nullable=False),
    C("finding", S, nullable=False),
    C("fact", S, nullable=False),
    C("relation", S, nullable=False),
    C("position", I, nullable=False),
    PrimaryKeyConstraint(*scope, "finding", "fact"),
    reference("fact_versions", "fact"),
    reference("finding_revisions", "finding"),
)

rule_releases = Table(
    "rule_releases",
    meta,
    key(),
    *(
        C(field, S, nullable=False)
        for field in (
            "institution",
            "product",
            "jurisdiction",
            "effective",
            "source_digest",
            "policy_digest",
            "review_status",
        )
    ),
    C("until", S),
    U("institution", "product", "jurisdiction", "effective"),
)
release_manifests = Table(
    "release_manifests",
    meta,
    key(),
    C("release_id", S, nullable=False),
    FK(["release_id"], ["rule_releases.id"]),
    C("reviewer", S, nullable=False),
    C("signature", S, nullable=False),
    data(),
)
rule_decisions = scoped(
    "rule_decisions",
    C("snapshot", S, nullable=False),
    C("release_id", S),
    data(),
    PrimaryKeyConstraint("tenant", "cid", "snapshot"),
    FK(
        ["tenant", "cid", "snapshot"],
        ["snapshots.tenant", "snapshots.cid", "snapshots.id"],
    ),
    FK(["release_id"], ["rule_releases.id"]),
)


def request_scope():
    return [
        C("request_id", S, nullable=False),
        C("generation", I, nullable=False),
        CheckConstraint("generation > 0"),
    ]


request_columns = ("tenant", "cid", "request_id", "generation")


def request_fk(table):
    return FK(request_columns, [f"{table}.{key}" for key in request_columns])


requests = scoped(
    "evidence_requests",
    *request_scope(),
    PrimaryKeyConstraint(*request_columns),
    U("tenant", "cid", "generation"),
    C("snapshot", S, nullable=False),
    FK(scope, ["snapshots.tenant", "snapshots.cid", "snapshots.id"]),
    data(),
)
dependencies = scoped(
    "request_dependencies",
    *request_scope(),
    C("finding", S, nullable=False),
    PrimaryKeyConstraint(*request_columns, "finding"),
    request_fk("evidence_requests"),
)
responses = scoped(
    "evidence_responses",
    *request_scope(),
    PrimaryKeyConstraint(*request_columns),
    request_fk("evidence_requests"),
    data(),
)
interpretations = scoped(
    "evidence_interpretations",
    *request_scope(),
    PrimaryKeyConstraint(*request_columns),
    request_fk("evidence_responses"),
    data(),
)
plans = scoped(
    "investigation_plans",
    key(),
    C("snapshot", S, nullable=False),
    FK(scope, ["snapshots.tenant", "snapshots.cid", "snapshots.id"]),
    data(),
)


def snapshot_fk():
    return FK(scope, ["snapshots.tenant", "snapshots.cid", "snapshots.id"])


allocations = scoped(
    "action_allocations",
    C("snapshot", S, nullable=False),
    snapshot_fk(),
    C("operation", S, nullable=False),
    C("component", S, nullable=False),
    C("finding", S, nullable=False),
    C("amount", Numeric(16, 2), nullable=False),
    CheckConstraint("amount > 0"),
    PrimaryKeyConstraint("tenant", "cid", "operation", "finding"),
)
Index("ix_allocation_component", allocations.c.tenant, allocations.c.component)
settlements = scoped(
    "allocation_settlements",
    C("operation", S, nullable=False),
    C("finding", S, nullable=False),
    C("status", S, nullable=False),
    CheckConstraint("status IN ('verified','released')"),
    PrimaryKeyConstraint("tenant", "cid", "operation", "finding"),
    FK(
        ["tenant", "cid", "operation", "finding"],
        [
            "action_allocations.tenant",
            "action_allocations.cid",
            "action_allocations.operation",
            "action_allocations.finding",
        ],
    ),
)
dispositions = scoped(
    "finding_dispositions",
    key(),
    C("snapshot", S, nullable=False),
    snapshot_fk(),
    C("finding", S, nullable=False),
    C("reviewer", S, nullable=False),
    FK(["tenant", "reviewer"], ["memberships.tenant", "memberships.id"]),
    C("revision", I, nullable=False),
    U("tenant", "cid", "revision", "finding"),
    data(),
)

job_scope = Index("ux_jobs_scope", jobs.c.tenant, jobs.c.cid, jobs.c.id, unique=True)
jobs_due = Index("ix_jobs_due", jobs.c.tenant, jobs.c.status, jobs.c.until)
steps = scoped(
    "accepted_steps",
    C("job", S, nullable=False),
    C("stage", S, nullable=False),
    C("claim", I, nullable=False),
    C("accepted", Float, nullable=False),
    PrimaryKeyConstraint("tenant", "cid", "job", "stage"),
    FK(
        ["tenant", "cid", "job"],
        ["outbox_jobs.tenant", "outbox_jobs.cid", "outbox_jobs.id"],
    ),
    data(),
)
deadlines = scoped(
    "request_deadlines",
    *request_scope(),
    PrimaryKeyConstraint(*request_columns),
    request_fk("evidence_requests"),
    C("due", Float, nullable=False),
    C("wake", Float, nullable=False),
    C("status", S, nullable=False),
    data(),
)
Index("ix_deadlines_due", deadlines.c.tenant, deadlines.c.status, deadlines.c.wake)
dispatch = Table(
    "tenant_dispatch",
    meta,
    tenant(),
    PrimaryKeyConstraint("tenant"),
    FK(["tenant"], ["organizations.id"]),
    C("billing", S),
    C("last_claim", Float, nullable=False),
)

# 011
changes_index = Index(
    "ix_case_changes", events.c.tenant, events.c.cid, events.c.version
)
assignment_index = Index(
    "ix_assignments", participants.c.tenant, participants.c.actor, participants.c.cid
)
report_parts = scoped(
    "report_parts",
    C("digest", S, nullable=False),
    PrimaryKeyConstraint("tenant", "cid", "digest"),
    data(),
)
stages = scoped(
    "upload_stages",
    key(),
    C("expires", Float, nullable=False),
    C("state", S, nullable=False),
)
Index("ix_stage_expiry", stages.c.tenant, stages.c.expires)
tenant_requests = Table(
    "tenant_provider_requests",
    meta,
    tenant(),
    C("day", S, nullable=False),
    C("reserved", I, nullable=False),
    PrimaryKeyConstraint("tenant", "day"),
    FK(["tenant"], ["organizations.id"]),
)
