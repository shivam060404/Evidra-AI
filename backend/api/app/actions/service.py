import json
from decimal import Decimal

from fastapi import HTTPException

from backend.packages.rules_engine.kfs import current_rules
from backend.packages.rules_engine.policy import authorize, version

from ..core.db import uid
from ..core.http import digest


def fingerprint(payload):
    return digest(json.dumps(payload, sort_keys=True))


def proposal_status(row, kind):
    d = row["data"]
    r = d.get("result")
    reason = authorize(kind, "analyst", row["status"])
    if reason != "ALLOW":
        return reason
    if not r or not r["findings"] or d.get("busy"):
        return "No actionable findings"
    if d.get("question"):
        return "Await borrower clarification"
    if any(
        x["status"]
        in ("approved", "pending", "admitted", "submitted", "unknown", "exception")
        or (x["status"] == "verified" and x["payload"]["kind"] == kind)
        for x in d["actions"]
    ):
        return "Existing action"
    if kind == "adjustment" and (
        r["review"] is None
        or d.get("sandbox_original_credit", r.get("credit")) != r.get("credit")
        or Decimal(r["review"]) <= 0
        or set(r["findings"]) - {"insurance", "fee"}
        or Decimal(r["expected"]) != Decimal(r["credit"]) + Decimal(r["review"])
        or not current_rules(d)
        or any(
            f["origin"] == "reported"
            for doc in d["docs"].values()
            for f in doc["fields"].values()
        )
    ):
        return "Manual review required"

    return reason


def propose(c, row, actor, kind, fault):
    reason = proposal_status(row, kind)
    if reason != "ALLOW":
        raise HTTPException(409, reason)
    d = row["data"]
    r = d["result"]
    key = uid()
    v = len(d["actions"]) + 1
    payload = dict(
        tenant=row["tenant"],
        case=row["id"],
        loan=d["loan"],
        snapshot=d["snapshot"],
        policy=version,
        rules_digest=fingerprint(d["rules"]),
        version=v,
        kind=kind,
        fault=fault,
        key=f"{row['tenant']}:{row['id']}:{key}:{v}",
        currency="INR",
        amount=r["review"] if kind == "adjustment" else None,
        expected=r.get("expected") if kind == "adjustment" else "reviewer",
        original=r.get("credit"),
    )
    x = dict(
        id=key,
        payload=payload,
        digest=fingerprint(payload),
        proposer=actor,
        status="pending",
        policy=reason,
    )
    d["actions"].append(x)
    row["status"] = "Review"
    d["owner"] = "reviewer"
    return x


def source_valid(payload, data):
    return payload["kind"] == "review_task" or (
        payload.get("rules_digest") == fingerprint(data.get("rules"))
        and current_rules(data)
    )
