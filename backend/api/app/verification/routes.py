from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import Field

from ..actions.balances import paid
from ..core.db import enqueue, save
from ..core.http import Edit, access, api, auth, write
from ..regulations.registry import current
from .findings import choices, idle, record, resolved, verified


@api.get("/actions/{key}/verification")
def verification(key: str, case: str, ctx=Depends(auth)):
    d = access(ctx, case)["data"]
    if ctx[3] == "borrower":
        raise HTTPException(403)
    for x in d["actions"]:
        if x["id"] == key:
            return {"status": x["status"], "readback": x.get("verification")}
    raise HTTPException(404)


class Disposition(Edit):
    case: str
    snapshot: str
    outcome: Literal[
        "verified_correction",
        "supported_no_action",
        "resolved_by_new_evidence",
        "open_escalation",
    ]
    facts: list[str] = Field(min_length=1, max_length=32)
    reason: str = Field(min_length=5, max_length=500, pattern=r"\S")


@api.post("/findings/{finding}/dispositions")
def disposition(finding: str, body: Disposition, ctx=Depends(auth)):
    def decide(c, row, actor):
        if body.snapshot != row["data"].get("snapshot"):
            raise HTTPException(409, "Stale snapshot")
        record(c, row, actor, finding, body.outcome, body.facts, body.reason)
        save(
            c,
            row,
            actor,
            "Finding disposition recorded",
            finding=finding,
            outcome=body.outcome,
        )
        return {"id": row["id"]}

    return write(ctx, body.case, body, ["reviewer"], decide)


class Closure(Edit):
    dispositions: dict[str, str] = Field(default_factory=dict)
    reason: str = Field(min_length=5, max_length=500, pattern=r"\S")


@api.post("/cases/{cid}/closure")
def close(cid: str, body: Closure, ctx=Depends(auth)):
    def finish(c, row, a):
        d = row["data"]
        r = d.get("result")
        if (
            not idle(row)
            or not r
            or r["review"] is None
            or d.get("credit_conflict")
            or len(body.reason.strip()) < 5
            or not current(c, row)
            or any(a == x["proposer"] for x in d["actions"])
            or (paid(d) and not verified(c, row))
        ):
            raise HTTPException(409, "Resolve every finding")
        if body.dispositions:
            # Legacy single-fee close still requires complete cited read-back.
            if r["findings"] != ["fee"] or set(body.dispositions) != {"fee"}:
                raise HTTPException(409, "Verification required")
            record(
                c,
                row,
                a,
                "fee",
                "verified_correction",
                choices(d)["fee"]["facts"],
                body.dispositions["fee"],
            )
        if not resolved(d):
            raise HTTPException(409, "Verification required")
        d["closure"] = {
            "reason": body.reason.strip(),
            "reviewer": a,
            "snapshot": d["snapshot"],
            "dispositions": {
                k: v["reason"] for k, v in d.get("dispositions", {}).items()
            },
        }
        row["status"] = "Closed"
        d["owner"] = "reviewer"
        save(c, row, a, "Disposition recorded")
        return {"id": cid}

    return write(ctx, cid, body, ["reviewer"], finish)


class Reconciliation(Edit):
    reason: str = Field(min_length=5, max_length=500, pattern=r"\S")


@api.post("/cases/{cid}/actions/{key}/reconciliation", status_code=202)
def reconcile_action(cid: str, key: str, body: Reconciliation, ctx=Depends(auth)):
    def queue(c, row, reviewer):
        data = row["data"]
        action = next((x for x in data["actions"] if x["id"] == key), None)
        if (
            not action
            or action["status"] not in ("unknown", "exception")
            or action.get("recovery_pending")
            or not action.get("manual_review")
            or action["payload"]["snapshot"] != data.get("snapshot")
        ):
            raise HTTPException(409, "No operation awaiting manual reconciliation")
        action["status"] = "unknown"
        action["recovery_pending"] = True
        row["status"] = "Reconciling"
        data["owner"] = "worker"
        job = enqueue(c, row, "verify", action=key, attempt=0, recovery=True)
        save(
            c,
            row,
            reviewer,
            "Independent read-back requested",
            action=key,
            job=job,
            reason=body.reason.strip(),
        )
        return {"id": cid, "job": job}

    return write(ctx, cid, body, ["reviewer"], queue)
