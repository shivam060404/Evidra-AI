"""Read-only projections. Never return raw jobs, provider IDs or transcripts."""

import time
from datetime import UTC, datetime

from fastapi import Depends, HTTPException
from sqlalchemy import and_, select

from ..core.db import (
    cases,
    deadlines,
    dependencies,
    events,
    jobs,
    participants,
    request_columns,
    snapshots,
    tenant_requests,
)
from ..core.http import access, api, auth
from ..core.settings import cfg
from ..core.telemetry import identity
from ..reconciliation.summary import portfolio


def facts(d, name):
    link = next((item for item in d["result"]["links"] if item["name"] == name), {})
    return [
        {**ref, "value": d["docs"][ref["document"]]["fields"][ref["field"]]["value"]}
        for ref in link.get("locators", [])
    ]


@api.get("/cases/{cid}/timeline")
def timeline(cid: str, ctx=Depends(auth)):
    c, t, _, role, _ = ctx
    row = access(ctx, cid)
    if role not in ("reviewer", "analyst"):
        raise HTTPException(403)
    d = row["data"]
    history = []
    prior = {}
    revisions = c.execute(
        select(
            snapshots.c.id,
            snapshots.c.version,
            snapshots.c.data,
            events.c.at,
            events.c.transition,
        )
        .outerjoin(
            events,
            (snapshots.c.cid == events.c.cid)
            & (snapshots.c.tenant == events.c.tenant)
            & (snapshots.c.version == events.c.version),
        )
        .where(
            snapshots.c.tenant == t,
            snapshots.c.cid == cid,
            snapshots.c.version <= row["version"],
        )
        .order_by(snapshots.c.version)
    )
    known = set()
    for snap in revisions:
        data = snap.data
        if not data.get("result"):
            continue
        current = snap.id == d.get("snapshot")
        result = data["result"]
        known.update(result["findings"])
        known.update(data.get("prior_findings", []))
        for issue in sorted(known):
            sources = facts(data, issue)
            previous = prior.get(issue)
            prior[issue] = sources
            if not sources and issue not in result["findings"]:
                continue
            disposition = d.get("dispositions", {}).get(issue) if current else None
            state = (disposition or {}).get("outcome") or (
                "open" if issue in result["findings"] else "no current mismatch"
            )
            changed = previous is not None and previous != sources
            cause = data.get("change") if changed else None
            if (
                not cause
                and previous is not None
                and data.get("messages")
                and data["messages"][-1]["run"] == data["run"]
            ):
                cause = "Borrower reply recorded"
            history.append(
                {
                    "issue": issue,
                    "version": snap.version,
                    "at": snap.at,
                    "current": current,
                    "state": state,
                    "previous": previous,
                    "sources": sources,
                    "cause": cause or snap.transition or "Source comparison",
                    "uncertainty": (disposition or {}).get("reason")
                    or (result.get("reason") if issue == "incomplete" else None)
                    or (
                        "Authorization remains unverified"
                        if issue == "insurance" and issue in result["findings"]
                        else "Review supporting evidence"
                        if issue in result["findings"]
                        else "Confirm the revised evidence"
                    ),
                    "owner": d.get("owner") if current else data.get("owner"),
                    "waits": [],
                }
            )
    active = {item["issue"]: item for item in history if item["current"]}
    q = (
        select(deadlines, dependencies.c.finding)
        .join(
            dependencies,
            and_(*(deadlines.c[k] == dependencies.c[k] for k in request_columns)),
        )
        .where(
            deadlines.c.tenant == t,
            deadlines.c.cid == cid,
            deadlines.c.status.in_(["active", "escalated"]),
        )
        .order_by(deadlines.c.due)
    )
    for wait in c.execute(q):
        if wait.finding in active:
            active[wait.finding]["waits"].append(
                {
                    "reason": wait.data["reason"],
                    "owner": wait.data["target"]
                    if wait.status == "escalated"
                    else wait.data["owner"],
                    "due": wait.due,
                    "status": wait.status,
                }
            )
    from types import SimpleNamespace

    totals = portfolio([SimpleNamespace(**row)])
    return {
        "version": row["version"],
        "history": history[::-1],
        "review": totals["review"]
        if d.get("result", {}).get("review") is not None
        else None,
        "verified": totals["verified"],
    }


@api.get("/operations")
def operations(ctx=Depends(auth)):
    c, t, a, role, _ = ctx
    if cfg.access_mode != "private" or role != "reviewer":
        raise HTTPException(403, "Private reviewer session required")
    visible = select(participants.c.cid).where(
        participants.c.tenant == t, participants.c.actor == a
    )
    rows = c.execute(
        select(cases).where(cases.c.tenant == t, cases.c.id.in_(visible))
    ).all()
    now = time.time()
    queue = []
    failures = 0
    recovered = 0
    for job in c.execute(
        select(jobs.c.status, jobs.c.data).where(
            jobs.c.tenant == t, jobs.c.cid.in_(visible)
        )
    ):
        if job.status in ("pending", "leased"):
            queue.append(max(0, int(now - job.data.get("enqueued_at", now))))
        failures += int(job.status == "failed")
        recovered += int(
            job.status == "done"
            and bool(
                job.data.get("recovery")
                or job.data.get("previous_job")
                or job.data.get("abandoned")
            )
        )
    waiting = set(
        c.scalars(
            select(deadlines.c.cid).where(
                deadlines.c.tenant == t,
                deadlines.c.cid.in_(visible),
                deadlines.c.status == "active",
            )
        )
    )
    day = datetime.now(UTC).date().isoformat()
    reserved = (
        c.scalar(select(tenant_requests.c.reserved).filter_by(tenant=t, day=day)) or 0
    )
    pages = []
    tokens = []
    verified = exceptions = 0
    for row in rows:
        d = row.data
        for doc in [*d["docs"].values(), *d.get("document_history", {}).values()]:
            count = doc.get("usage", {}).get("pages_processed")
            if type(count) is int:
                pages.append(count)
        count = (d.get("suggestion", {}).get("usage") or {}).get("total_tokens")
        if type(count) is int:
            tokens.append(count)
        for action in d["actions"]:
            verified += int(action["status"] == "verified")
            exceptions += int(action["status"] in ("unknown", "exception"))
    return {
        "mode": cfg.mode,
        "revision": identity()["revision"],
        "queue": len(queue),
        "oldest": max(queue, default=0),
        "failed": failures,
        "waiting": len(waiting),
        "recovered": recovered,
        "verified": verified,
        "unresolved": exceptions,
        "reserved": reserved,
        "limit": cfg.tenant_requests_per_day,
        "pages": sum(pages) if pages else None,
        "tokens": sum(tokens) if tokens else None,
    }
