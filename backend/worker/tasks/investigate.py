from backend.api.app.core.db import engine, rule_decisions, snapshots, uid
from backend.api.app.investigations.records import record
from backend.api.app.regulations.registry import decision
from backend.packages.agents.investigation.clarifications import current_replies
from backend.packages.agents.orchestrator.graph import investigate


def run(row, p):
    d = row["data"]
    if p["run"] != d.get("run"):
        raise ValueError("Stale investigation")
    resume = p["resume"]
    if not resume:
        d["snapshot"] = uid()
    if p.get("reviewer_resume"):
        if (
            d.get("question") != "reviewer"
            or p["source_snapshot"] != d["snapshot"]
            or len(current_replies(d)) != 1
            or not current_replies(d)[0].get("confirmed")
        ):
            raise ValueError("Stale reviewer request")
        from backend.packages.agents.investigation.planner import route

        d.pop("plan", None)
        route(d, current_replies(d)[0], None)
        d.pop("question")
        d.pop("question_id")
        d.pop("generation", None)
        d.pop("affected", None)
        d["next"] = "review"
        d["owner"] = "analyst"
        d["review_note"] = "Reviewer request answered. Verify the reported evidence."
        row["status"] = "Review"
    else:

        def evaluate(data):
            # Only the global, read-only registry is needed outside the commit.
            with engine.connect() as c:
                return decision(c, data)

        investigate(row, resume, evaluate)
    if resume and not d.get("question"):
        d["snapshot"] = uid()
    d.pop("busy", None)
    return row


def commit(c, row):
    d = row["data"]
    snapshot_written = c.scalar(
        snapshots.select()
        .with_only_columns(snapshots.c.id)
        .where(
            snapshots.c.tenant == row["tenant"],
            snapshots.c.cid == row["id"],
            snapshots.c.id == d["snapshot"],
        )
    )
    if snapshot_written:
        record(c, row)
        return "Follow-up evidence requested"
    audit = decision(c, d)
    d["rules"] = audit["rules"]
    d["rule_release"] = {k: v for k, v in audit.items() if k != "rules"}
    if not audit["release_id"]:
        d["recommendation"] = "review_task"
        d["review_note"] = "No applicable validated release. Manual review required."
    if d["result"].get("credit"):
        from backend.packages.integrations.sandbox import Sandbox

        bank = Sandbox(c, row)
        bank.seed(d["result"]["credit"])
        original = next(
            (
                entry
                for entry in bank.list_transactions()
                if entry["operation"] == "original:" + row["id"]
            ),
            None,
        )
        if original:
            d["sandbox_original_credit"] = original["amount"]
    c.execute(
        snapshots.insert().values(
            id=d["snapshot"],
            tenant=row["tenant"],
            cid=row["id"],
            version=row["version"] + 1,
            data={
                k: v for k, v in d.items() if k not in ("checkpoint", "new_internal")
            },
        )
    )
    c.execute(
        rule_decisions.insert().values(
            tenant=row["tenant"],
            cid=row["id"],
            snapshot=d["snapshot"],
            release_id=audit["release_id"],
            data=audit,
        )
    )
    record(c, row)
    return (
        "Evidence requested" if d.get("question") else "Investigation ready for review"
    )
