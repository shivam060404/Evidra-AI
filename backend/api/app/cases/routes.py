from typing import Literal

from fastapi import Depends

from backend.packages.ai_gateway.schemas.intake import available

from ..actions.service import proposal_status
from ..core.db import cases, members, participants, save, select, uid
from ..core.http import Body, access, api, auth, write
from ..core.ownership import new_owner
from ..core.settings import cfg
from ..documents import routes as document_routes


class Create(Body):
    variant: Literal["clean", "disputed", "ambiguous"] = "disputed"


@api.post("/cases")
def create(body: Create, ctx=Depends(auth)):
    def add(c, row, a):
        t = ctx[1]
        ref = {"clean": "002", "ambiguous": "003", "disputed": "001"}[body.variant]
        row = {
            "id": uid(),
            "tenant": t,
            "version": 0,
            "engine_version": new_owner(t),
            "status": "Intake",
            "data": {
                "mode": cfg.mode,
                "scope": {
                    "institution": "commercial bank",
                    "product": "MSME term loan",
                    "jurisdiction": "IN",
                },
                "variant": body.variant,
                "loan": "DEMO-MSME-" + ref,
                "docs": {},
                "messages": [],
                "actions": [],
                "owner": "analyst",
            },
        }
        c.execute(cases.insert().values(**row))
        for actor in c.scalars(select(members.c.id).where(members.c.tenant == t)):
            c.execute(
                participants.insert().values(tenant=t, cid=row["id"], actor=actor)
            )
        save(c, row, a, "Case opened")
        return {"id": row["id"], "version": 1}

    return write(ctx, None, body, ["analyst"], add)


@api.get("/cases")
def queue(ctx=Depends(auth)):
    c, t, a, *_ = ctx
    return [
        {
            "id": r.id,
            "status": r.status,
            "version": r.version,
            "loan": r.data["loan"],
            "owner": r.data["owner"],
            "variant": r.data["variant"] if ctx[3] != "borrower" else "MSME",
        }
        for r in c.execute(
            select(cases)
            .join(participants)
            .where(cases.c.tenant == t, participants.c.actor == a)
        )
    ]


def public(row, role, c):
    row["data"].pop("checkpoint", None)
    if role != "borrower" and row["data"].get("result"):
        from ..actions.balances import paid
        from ..regulations.registry import current
        from ..verification.findings import choices, idle, resolved

        d = row["data"]
        d["verified_credit"] = format(paid(d), ".2f")
        if role == "reviewer" and idle(row):
            d["finding_options"] = choices(d)
            d["can_close"] = bool(
                resolved(d) and not d.get("credit_conflict") and current(c, row)
            )
    if role == "analyst" and row["status"] == "Review":
        from ..actions.balances import remaining

        if row["data"].get("result"):
            row["data"]["remaining_fee"] = format(remaining(c, row), ".2f")

        row["data"]["available_actions"] = [
            kind
            for kind in ("adjustment", "review_task")
            if proposal_status(c, row, kind) == "ALLOW"
        ]
    if role == "borrower":
        row["data"] = {
            k: v
            for k, v in row["data"].items()
            if k
            in (
                "loan",
                "messages",
                "question",
                "explanation",
                "owner",
                "run",
                "question_id",
                "generation",
                "attachment_notice",
                "busy",
            )
        }
    data = row["data"]
    catalog = document_routes.replacement_catalog / data["loan"]
    if role == "analyst":
        data["replacement_kinds"] = [
            kind
            for kind, doc in data["docs"].items()
            if doc["status"] in {"ready", "review", "failed"}
            and available(catalog / kind)
        ]
    if role == "borrower":
        data["can_attach"] = bool(
            data.get("question") and available(catalog / "attachments")
        )
    return row


@api.get("/cases/{cid}")
def detail(cid: str, ctx=Depends(auth)):
    return public(access(ctx, cid), ctx[3], ctx[0])


@api.get("/portfolio")
def portfolio_view(ctx=Depends(auth)):
    from fastapi import HTTPException

    from ..reconciliation.summary import portfolio

    c, t, a, role, _ = ctx
    if role == "borrower":
        raise HTTPException(403)
    return portfolio(
        c.execute(
            select(cases)
            .join(participants)
            .where(cases.c.tenant == t, participants.c.actor == a)
        )
    )
