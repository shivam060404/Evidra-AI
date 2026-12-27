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
    kind: Literal["adjustment", "review_task"]
    fault: Literal["normal", "delayed", "rejected", "timeout", "incorrect"] = "normal"


@api.post("/cases/{cid}/actions")
def proposal(cid: str, body: Proposal, ctx=Depends(auth)):
    def add(c, row, a):
        x = propose(c, row, a, body.kind, body.fault)
        save(c, row, a, "Sandbox proposal", action=x["id"], policy=x["policy"])
        return dict(id=cid, action=x["id"])

    return write(ctx, cid, body, ["analyst"], add)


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
            raise HTTPException(409, "Invalid proposal")
        if body.decision == "approve" and not source_valid(x["payload"], d):
            raise HTTPException(409, "Rule source changed. Review the evidence again.")
        if body.decision == "request" and d.get("clarification_counts", {}).get(
            "reviewer", 0
        ):
            raise HTTPException(
                409, "This investigation has already requested reviewer follow-up"
            )
        decision = dict(
            **body.model_dump(),
            reviewer=a,
            expires=time.time() + 900,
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
            d["owner"] = "borrower"
            d["next"] = "reviewer"
            row["status"] = "AwaitingEvidence"
        save(c, row, a, "Reviewer " + body.decision, action=key)
        return dict(id=row["id"], status=x["status"])

    return write(ctx, body.case, body, ["reviewer"], record)
