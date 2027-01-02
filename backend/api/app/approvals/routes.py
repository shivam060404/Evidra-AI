import logging
import time
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import Field

from backend.packages.agents.investigation.clarifications import REVIEWER, open_question
from backend.packages.rules_engine.policy import authorize, version

from ..actions.service import fingerprint, propose, source_valid
from ..core.db import approvals, enqueue, save
from ..core.http import Edit, api, auth, write


class Proposal(Edit):
    currency: Literal["INR"] = "INR"
    allocations: dict[str, str] | None = None
    kind: Literal["adjustment", "review_task"]
    fault: Literal["normal", "delayed", "rejected", "timeout", "incorrect"] = "normal"


@api.post("/cases/{cid}/actions")
def proposal(cid: str, body: Proposal, ctx=Depends(auth)):
    def add(c, row, a):
        x = propose(c, row, a, body.kind, body.fault, body.allocations)
        save(c, row, a, "Sandbox proposal", action=x["id"], policy=x["policy"])
        return {"id": cid, "action": x["id"]}

    return write(ctx, cid, body, ["analyst"], add)


@api.post("/cases/{cid}/proposals")
def allocated_proposal(cid: str, body: Proposal, ctx=Depends(auth)):
    if body.kind == "adjustment" and not body.allocations:
        raise HTTPException(422, "Specify an allocation")
    return proposal(cid, body, ctx)


class Decision(Edit):
    case: str
    digest: str
    decision: Literal["approve", "reject", "request"]
    reason: str = Field(min_length=5, max_length=500, pattern=r"\S")


@api.post("/approvals/{key}/decisions")
def decide(key: str, body: Decision, ctx=Depends(auth)):
    def record(c, row, a):
        d = row["data"]
        x = next((v for v in d["actions"] if v["id"] == key), None)
        if (
            not x
            or x["status"] != "pending"
            or a == x["proposer"]
            or x["digest"] != body.digest
            or fingerprint(x["payload"]) != body.digest
            or x["payload"]["snapshot"] != d.get("snapshot")
            or x["payload"]["policy"] != version
            or authorize("decide", "reviewer", row["status"]) != "ALLOW"
        ):
            logging.getLogger("evidra.approvals").warning(
                "Approval denied · invalid actor, state or payload"
            )
            raise HTTPException(409, "Invalid proposal")
        if body.decision == "approve" and (
            x["payload"].get("proposer") != x["proposer"]
            or x["payload"].get("expires", 0) <= time.time()
            or not source_valid(c, x["payload"], row)
        ):
            logging.getLogger("evidra.approvals").warning(
                "Approval denied · expired or stale authorization"
            )
            raise HTTPException(
                409,
                "Proposal expired or evidence, policy or available balance changed.",
            )
        if body.decision == "request" and d.get("clarification_counts", {}).get(
            "reviewer", 0
        ):
            raise HTTPException(
                409, "This investigation has already requested reviewer follow-up"
            )
        decision = dict(
            **body.model_dump(),
            reviewer=a,
            expires=x["payload"].get("expires", 0),
            payload=x["payload"],
        )
        c.execute(
            approvals.insert().values(
                id=key, tenant=row["tenant"], cid=row["id"], data=decision
            )
        )
        x["decision"] = decision
        x["status"] = {
            "approve": "approved",
            "reject": "rejected",
            "request": "evidence requested",
        }[body.decision]
        d["owner"] = "analyst"
        if x["status"] == "approved":
            d["owner"] = "worker"
            enqueue(c, row, "admit", action=key)
        if body.decision == "request":
            open_question(d, "reviewer", REVIEWER)
            from ..investigations.records import register

            register(c, row, d)
            d["owner"] = "borrower"
            d["next"] = "reviewer"
            row["status"] = "AwaitingEvidence"
        save(c, row, a, "Reviewer " + body.decision, action=key)
        return {"id": row["id"], "status": x["status"]}

    return write(ctx, body.case, body, ["reviewer"], record)
