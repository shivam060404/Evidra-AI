from backend.api.app.core.db import snapshots, uid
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
        d.pop("question")
        d.pop("question_id")
        d["next"] = "review"
        d["owner"] = "analyst"
        d["review_note"] = "Reviewer request answered. Verify the reported evidence."
        row["status"] = "Review"
    else:
        investigate(row, resume)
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
        return "Follow-up evidence requested"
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
            data={k: v for k, v in d.items() if k != "checkpoint"},
        )
    )
    return (
        "Evidence requested" if d.get("question") else "Investigation ready for review"
    )
