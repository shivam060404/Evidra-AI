from typing import Literal

from fastapi import Depends

from ..actions.service import proposal_status
from ..core.db import cases, members, participants, save, select, uid
from ..core.http import Body, access, api, auth, write
from ..core.settings import cfg


class Create(Body):
    variant: Literal["clean", "disputed", "ambiguous"] = "disputed"


@api.post("/cases")
def create(body: Create, ctx=Depends(auth)):
    def add(c, row, a):
        t = ctx[1]
        ref = {"clean": "002", "ambiguous": "003", "disputed": "001"}[body.variant]
        row = dict(
            id=uid(),
            tenant=t,
            version=0,
            status="Intake",
            data=dict(
                mode=cfg.mode,
                variant=body.variant,
                loan="DEMO-MSME-" + ref,
                docs={},
                messages=[],
                actions=[],
                owner="analyst",
            ),
        )
        c.execute(cases.insert().values(**row))
        for actor in c.scalars(select(members.c.id).where(members.c.tenant == t)):
            c.execute(
                participants.insert().values(tenant=t, cid=row["id"], actor=actor)
            )
        save(c, row, a, "Case opened")
        return dict(id=row["id"], version=1)

    return write(ctx, None, body, ["analyst"], add)


@api.get("/cases")
def queue(ctx=Depends(auth)):
    c, t, a, *_ = ctx
    return [
        dict(
            id=r.id,
            status=r.status,
            version=r.version,
            loan=r.data["loan"],
            owner=r.data["owner"],
            variant=r.data["variant"] if ctx[3] != "borrower" else "MSME",
        )
        for r in c.execute(
            select(cases)
            .join(participants)
            .where(cases.c.tenant == t, participants.c.actor == a)
        )
    ]


def public(row, role):
    row["data"].pop("checkpoint", None)
    if role == "analyst" and row["status"] == "Review":
        row["data"]["available_actions"] = [
            kind
            for kind in ("adjustment", "review_task")
            if proposal_status(row, kind) == "ALLOW"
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
                "attachment_notice",
                "busy",
            )
        }
    return row


@api.get("/cases/{cid}")
def detail(cid: str, ctx=Depends(auth)):
    return public(access(ctx, cid), ctx[3])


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
