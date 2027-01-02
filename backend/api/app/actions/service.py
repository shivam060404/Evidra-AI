import json
import re
import time
from decimal import Decimal

from fastapi import HTTPException

from backend.api.app.core.settings import cfg
from backend.packages.agents.verification.readback import baseline_valid
from backend.packages.financial_engine.reconcile import reconcile
from backend.packages.integrations.sandbox import Sandbox
from backend.packages.rules_engine.policy import authorize, version

from ..core.db import uid
from ..core.http import digest
from ..regulations.registry import current
from .balances import paid, remaining


def fingerprint(payload):
    return digest(json.dumps(payload, sort_keys=True))


def evidence_matches(c, row):
    if row["engine_version"] == "v1":
        return True
    from ..core.db import select, snapshots
    from ..evidence.projection import compare

    snap = (
        c.execute(
            select(snapshots).filter_by(
                tenant=row["tenant"], cid=row["id"], id=row["data"].get("snapshot")
            )
        )
        .mappings()
        .one_or_none()
    )
    return bool(
        snap and snap.data["result"] == row["data"].get("result") and compare(c, snap)
    )


def proposal_status(c, row, kind):
    d = row["data"]
    r = d.get("result")
    reason = authorize(kind, "analyst", row["status"])
    if reason != "ALLOW":
        return reason
    if (
        not r
        or (
            not r["findings"]
            and d.get("rule_release", {}).get("status") != "review required"
        )
        or d.get("busy")
    ):
        return "No actionable findings"
    if not evidence_matches(c, row):
        return "Evidence projection mismatch"
    if d.get("question"):
        return "Await borrower clarification"
    if any(
        x["status"]
        in ("approved", "pending", "admitted", "submitted", "unknown", "exception")
        or (x["status"] == "verified" and x["payload"]["kind"] == kind == "review_task")
        for x in d["actions"]
    ):
        return "Existing action"
    if kind == "adjustment" and (
        r["review"] is None
        or d.get("sandbox_original_credit", r.get("credit")) != r.get("credit")
        or (
            d.get("plan", {}).get("mode") == "active"
            and d["plan"]["validation"] == "rejected"
        )
        or d.get("credit_conflict")
        or not cfg.fee_adjustments
        or not r.get("remedy")
        or remaining(c, row) <= 0
        or set(r["findings"]) - {"insurance", "fee"}
        or not current(c, row)
        or reconcile(d["docs"], d["loan"]) != r
        or any(
            f["origin"] == "reported"
            for doc in d["docs"].values()
            for f in doc["fields"].values()
        )
    ):
        return "Manual review required"

    return reason


def propose(c, row, actor, kind, fault, allocations=None):
    reason = proposal_status(c, row, kind)
    if reason != "ALLOW":
        raise HTTPException(409, reason)
    d = row["data"]
    r = d["result"]
    key = uid()
    v = len(d["actions"]) + 1
    amount = expected = None
    before = []
    if kind == "adjustment":
        # Compatibility endpoint requests the original full supported fee only.
        if allocations is None:
            allocations = {"fee": r["remedy"]}
        if set(allocations) != {"fee"} or not re.fullmatch(
            r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,2})?", allocations["fee"]
        ):
            raise HTTPException(422, "Use an explicit INR fee amount")
        amount = Decimal(allocations["fee"])
        if not 0 < amount <= remaining(c, row):
            raise HTTPException(409, "Allocation exceeds remaining fee")
        expected = format(Decimal(r["credit"]) + paid(d) + amount, ".2f")
        amount = format(amount, ".2f")
        allocations = {"fee": amount}
        before = Sandbox(c, row).list_transactions()
        previous = next(
            (
                x["verification"]["entries"]
                for x in reversed(d["actions"])
                if x["status"] == "verified" and x["payload"]["kind"] == "adjustment"
            ),
            None,
        )
        if not baseline_valid(before, row, r["credit"], previous):
            raise HTTPException(409, "Ledger changed")
    elif allocations is not None:
        raise HTTPException(422, "Tasks cannot allocate funds")
    payload = {
        "engine_version": row["engine_version"],
        "proposer": actor,
        "expires": time.time() + 900,
        "allocations": allocations,
        "before": before,
        "tenant": row["tenant"],
        "case": row["id"],
        "loan": d["loan"],
        "snapshot": d["snapshot"],
        "policy": version,
        "rules_digest": fingerprint(d["rules"]),
        "version": v,
        "kind": kind,
        "fault": fault,
        "key": f"{row['tenant']}:{row['id']}:{key}:{v}",
        "currency": "INR",
        "amount": amount,
        "expected": expected if kind == "adjustment" else "reviewer",
        "original": r.get("credit"),
    }
    x = {
        "id": key,
        "payload": payload,
        "digest": fingerprint(payload),
        "proposer": actor,
        "status": "pending",
        "policy": reason,
    }
    d["actions"].append(x)
    row["status"] = "Review"
    d["owner"] = "reviewer"
    return x


def source_valid(c, payload, row, *, phase=None):
    data = row["data"]
    r = data["result"]
    if payload.get("engine_version", "v1") != row[
        "engine_version"
    ] or not evidence_matches(c, row):
        return False
    return payload["kind"] == "review_task" or (
        payload.get("rules_digest") == fingerprint(data.get("rules"))
        and not data.get("credit_conflict")
        and cfg.fee_adjustments
        and current(c, row)
        and r.get("remedy") is not None
        and payload.get("allocations") == {"fee": payload["amount"]}
        and 0
        < Decimal(payload["amount"])
        <= remaining(
            c,
            row,
            exclude=payload["key"] if phase == "dispatch" else None,
            lock=phase == "admit",
        )
        and payload["original"] == r["credit"]
        and Decimal(payload["expected"])
        == Decimal(r["credit"]) + paid(data) + Decimal(payload["amount"])
        and r == reconcile(data["docs"], data["loan"])
    )
