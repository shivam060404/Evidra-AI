import time

from backend.api.app.actions.service import fingerprint, source_valid
from backend.api.app.core.db import approvals, enqueue, select, uid, verifications
from backend.packages.agents.verification.readback import verify
from backend.packages.integrations.sandbox import Sandbox
from backend.packages.rules_engine.policy import authorize, version


def execute(c, row, j):
    d = row["data"]
    x = next(a for a in d["actions"] if a["id"] == j.data["action"])
    p = x["payload"]
    bank = Sandbox(c, row)
    if j.kind in ("admit", "dispatch"):
        if x["status"] != ("approved" if j.kind == "admit" else "admitted"):
            return "Obsolete command discarded"
        approval = c.scalar(
            select(approvals.c.data).where(
                approvals.c.tenant == row["tenant"],
                approvals.c.cid == row["id"],
                approvals.c.id == x["id"],
            )
        )
        valid = (
            approval
            and approval["decision"] == "approve"
            and approval["expires"] > time.time()
            and approval["reviewer"] != x["proposer"]
            and approval["digest"] == fingerprint(p) == x["digest"]
            and approval["payload"] == p
            and approval["case"] == row["id"]
            and p["loan"] == d["loan"]
            and source_valid(p, d)
            and p["snapshot"] == d.get("snapshot")
            and p["policy"] == version
            and p["tenant"] == row["tenant"]
            and p["case"] == row["id"]
        )
        reason = authorize("dispatch", "worker", row["status"], valid)
        if reason != "ALLOW":
            x["status"] = "invalidated"
            row["status"] = "Review"
            d["owner"] = "analyst"
            return reason
        if j.kind == "admit":
            row["status"] = "Executing"
            x["status"] = "admitted"
            enqueue(c, row, "dispatch", action=x["id"])
            return "Approved operation admitted"
        if p["kind"] == "adjustment":
            entries = bank.list_transactions()
            # A newly investigated statement cannot silently redefine the original receipt.
            if (
                len(entries) != 1
                or entries[0]["operation"] != "original:" + row["id"]
                or entries[0]["amount"] != p["original"]
                or entries[0]["loan"] != p["loan"]
                or entries[0]["currency"] != p["currency"]
            ):
                x["status"] = "invalidated"
                row["status"] = "Review"
                d["owner"] = "reviewer"
                return "Original receipt differs from proposal"
        if not bank.submit(p):
            x["status"] = "failed"
            row["status"] = "Review"
            d["owner"] = "analyst"
            return "Sandbox rejected operation"
        x["status"] = "unknown" if p["fault"] == "timeout" else "submitted"
        row["status"] = "Reconciling"
        enqueue(c, row, "verify", action=x["id"], attempt=0)
        return (
            "Response lost • lookup required"
            if x["status"] == "unknown"
            else "Sandbox submitted"
        )
    if x["status"] not in ("submitted", "unknown"):
        return "Already reconciled"
    attempt = j.data["attempt"]
    result = verify(bank, p, attempt)
    if result is None and attempt < 2:
        enqueue(c, row, "verify", **dict(j.data, attempt=attempt + 1))
        return "Read pending"
    x["verification"] = result or dict(ok=False)
    c.execute(
        verifications.insert().values(
            id=uid() if j.data.get("recovery") else x["id"],
            tenant=row["tenant"],
            cid=row["id"],
            data=dict(x["verification"], action=x["id"]),
        )
    )
    x["status"] = "verified" if x["verification"]["ok"] else "exception"
    row["status"] = (
        "Verified"
        if x["status"] == "verified" and p["kind"] == "adjustment"
        else "Review"
    )
    x.pop("recovery_pending", None)
    if x["status"] == "exception":
        x["manual_review"] = True
    else:
        x.pop("manual_review", None)
        if j.data.get("recovery"):
            d.pop("error", None)
    d["owner"] = "reviewer" if row["status"] == "Verified" else "analyst"
    return "Read-back " + x["status"]
