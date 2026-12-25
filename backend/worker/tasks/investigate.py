from backend.api.app.core.db import snapshots, uid
from backend.packages.agents.orchestrator.graph import investigate


def run(row, p):
    d = row["data"]
    if p["run"] != d.get("run"):
        raise ValueError("Stale investigation")
    resume = p["resume"]
    if not resume:
        d["snapshot"] = uid()
    investigate(row, resume)
    if resume:
        d["snapshot"] = uid()
    d.pop("busy", None)
    return row


def commit(c, row):
    d = row["data"]
    if d["result"].get("credit"):
        from backend.packages.integrations.sandbox import Sandbox

        Sandbox(c, row).seed(d["result"]["credit"])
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
