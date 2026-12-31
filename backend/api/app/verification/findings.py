"""Reviewer decisions on a single current evidence snapshot."""

from decimal import Decimal

from fastapi import HTTPException

from backend.packages.agents.verification.readback import same_entries
from backend.packages.integrations.sandbox import Sandbox
from backend.packages.shared.locators import locate

from ..actions.balances import paid
from ..core.db import dispositions, uid
from ..regulations.registry import current


def idle(row):
    d = row["data"]
    return (
        row["status"] in ("Review", "Verified")
        and not d.get("busy")
        and not d.get("question")
        and not any(
            a["status"]
            in {"pending", "approved", "admitted", "submitted", "unknown", "exception"}
            for a in d["actions"]
        )
    )


def issues(d):
    r = d["result"]
    names = list(r["findings"])
    for name in d.get("prior_findings", []):
        if name not in names and name != "incomplete":
            names.append(name)
    return names


def choices(d):
    r = d["result"]
    result = {}
    for name in issues(d):
        link = next((x for x in r["links"] if x["name"] == name), None)
        if not link or not link.get("locators"):
            continue
        options = ["open_escalation"]
        if all(ref["origin"] == "extracted" for ref in link["locators"]):
            if name not in r["findings"]:
                if r.get("checks", {}).get(
                    "premium" if name == "insurance" else name
                ) == "matched" and any(ref["version"] > 1 for ref in link["locators"]):
                    options.append("resolved_by_new_evidence")
            elif name == "fee" and r.get("remedy") and paid(d) == Decimal(r["remedy"]):
                options.append("verified_correction")
            elif name in ("schedule", "rate", "months") or (
                name == "fee"
                and r.get("variance")
                and Decimal(r["variance"]) <= 0
                and not paid(d)
            ):
                options.append("supported_no_action")
        result[name] = {
            "outcomes": options,
            "facts": link["facts"],
            "sources": link["locators"],
        }
    return result


def verified(c, row):
    d = row["data"]
    credits = [
        x
        for x in d["actions"]
        if x["status"] == "verified" and x["payload"]["kind"] == "adjustment"
    ]
    if not credits:
        return False
    if not all(
        x.get("verification", {}).get("ok")
        and x["payload"]["snapshot"] == d["snapshot"]
        and x["payload"].get("allocations") == {"fee": x["payload"]["amount"]}
        for x in credits
    ):
        return False
    return same_entries(
        Sandbox(c, row).list_transactions(), credits[-1]["verification"]["entries"]
    )


def record(c, row, actor, name, outcome, facts, reason):
    d = row["data"]
    option = choices(d).get(name) if idle(row) and d.get("result") else None
    existing = d.get("dispositions", {}).get(name)
    if (
        not option
        or outcome not in option["outcomes"]
        or len(reason.strip()) < 5
        or len(reason) > 500
        or sorted(facts) != sorted(option["facts"])
        or not facts
        or existing
        and (existing["outcome"] != "open_escalation" or outcome == "open_escalation")
        or any(actor == x["proposer"] for x in d["actions"])
        or any(
            locate(d["docs"], ref["document"], ref["field"]) != ref
            or d["docs"][ref["document"]]["fields"][ref["field"]].get("actor") == actor
            for ref in option["sources"]
        )
        or outcome != "open_escalation"
        and not current(c, row)
        or outcome == "verified_correction"
        and not verified(c, row)
    ):
        raise HTTPException(409, "Unsupported disposition or stale evidence")
    item = {
        "outcome": outcome,
        "facts": facts,
        "reason": reason.strip(),
        "reviewer": actor,
        "snapshot": d["snapshot"],
    }
    c.execute(
        dispositions.insert().values(
            id=uid(),
            tenant=row["tenant"],
            cid=row["id"],
            snapshot=d["snapshot"],
            finding=name,
            reviewer=actor,
            revision=row["version"] + 1,
            data=item,
        )
    )
    d.setdefault("dispositions", {})[name] = item
    d["owner"] = "analyst" if outcome == "open_escalation" else "reviewer"


def resolved(d):
    return all(
        (item := d.get("dispositions", {}).get(name))
        and item["outcome"] != "open_escalation"
        and item["snapshot"] == d["snapshot"]
        for name in issues(d)
    )
