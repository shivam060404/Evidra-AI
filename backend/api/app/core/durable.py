"""Evidence clocks are durable records, independent of provider leases."""

from time import time as now

from sqlalchemy import select

from .db import cases, deadlines, request_columns, save
from .ownership import eligible

DAY = 86400


def start(c, key, issue, owner):
    due = now() + 4 * DAY
    c.execute(
        deadlines.insert().values(
            **key,
            status="active",
            due=due,
            wake=due - DAY,
            data={"reason": issue, "owner": owner, "target": "reviewer", "reminder": 0},
        )
    )


def sync(c, row):
    d = row["data"]
    active = {x["question_id"] for x in d.get("internal_requests", [])}
    active.add(d.get("question_id"))
    answered = {m.get("question_id") for m in d.get("messages", [])}
    current = deadlines.update().where(
        deadlines.c.tenant == row["tenant"],
        deadlines.c.cid == row["id"],
        deadlines.c.status == "active",
    )
    if answered:
        c.execute(
            current.where(deadlines.c.request_id.in_(answered)).values(
                status="answered"
            )
        )
    remaining = active - {None}
    if row["status"] == "Closed":
        remaining = set()
    c.execute(
        current.where(deadlines.c.request_id.not_in(remaining)).values(
            status="cancelled"
        )
    )


def advance(c, tenant):
    # Lock case before timer, matching API writes. Recheck after acquiring both.
    t = deadlines.c
    due = (t.tenant == tenant) & (t.status == "active") & (t.wake <= now())
    candidates = (
        c.execute(
            select(deadlines)
            .join(cases)
            .where(due, eligible(cases))
            .order_by(t.wake)
            .limit(32)
        )
        .mappings()
        .all()
    )
    for candidate in candidates:
        row = (
            c.execute(
                select(cases)
                .filter_by(tenant=tenant, id=candidate.cid)
                .where(eligible(cases))
                .with_for_update(skip_locked=True)
            )
            .mappings()
            .first()
        )
        if not row or row.data.get("busy"):
            continue
        key = {k: candidate[k] for k in request_columns}
        timer = (
            c.execute(select(deadlines).filter_by(**key).where(due).with_for_update())
            .mappings()
            .first()
        )
        if not timer:
            continue
        d = row.data
        update = deadlines.update().filter_by(**key)
        if timer.due > now():
            c.execute(update.values(wake=timer.due, data=dict(timer.data, reminder=1)))
            label = "Evidence reminder due"
        else:
            c.execute(update.values(status="escalated"))
            d.setdefault("overdue", []).append(
                {
                    "request_id": timer.request_id,
                    "generation": timer.generation,
                    "due": timer.due,
                    "owner": timer.data["target"],
                    "reason": timer.data["reason"],
                }
            )
            row = dict(row)
            if d.get("question_id") == timer.request_id:
                for name in (
                    "question",
                    "question_id",
                    "generation",
                    "explanation",
                    "affected",
                ):
                    d.pop(name, None)
                row["status"] = "Review"
                d.update(owner=timer.data["target"], next="review")
            d["review_note"] = "Evidence overdue. Reviewer follow-up required."
            label = "Evidence overdue · reviewer escalation"
        save(
            c,
            dict(row),
            "worker",
            label,
            request_id=timer.request_id,
            generation=timer.generation,
        )
        return True
    return False
