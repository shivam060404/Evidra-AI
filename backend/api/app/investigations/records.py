"""Write request lineage in the same transaction as the case revision."""

from ..core.db import dependencies, interpretations, plans, requests, uid


def identity(row, request):
    return {
        "tenant": row["tenant"],
        "cid": row["id"],
        "request_id": request["question_id"],
        "generation": request["generation"],
    }


def register(c, row, request):
    d = row["data"]
    key = identity(row, request)
    c.execute(
        requests.insert().values(
            **key,
            snapshot=d["snapshot"],
            data={
                "run": d["run"],
                "issue": request["question"],
                "owner": request.get("owner", "borrower"),
                "prompt": request["explanation"],
            },
        )
    )
    from ..core.durable import start

    start(c, key, request["question"], "borrower" if request is d else "analyst")
    for finding in request["affected"]:
        c.execute(dependencies.insert().values(**key, finding=finding))


def record(c, row):
    d = row["data"]
    if d.get("question") and d.get("generation"):
        register(c, row, d)
    for request in d.pop("new_internal", []):
        register(c, row, request)
    plan = d.get("plan")
    if plan:
        plan["request_ids"] = [x["question_id"] for x in d.get("internal_requests", [])]
        if d.get("question_id"):
            plan["request_ids"].append(d["question_id"])
        c.execute(
            plans.insert().values(
                id=uid(),
                tenant=row["tenant"],
                cid=row["id"],
                snapshot=d["snapshot"],
                data=plan,
            )
        )
    reply = d.get("messages", [])[-1:]
    if reply and reply[0].get("run") == d["run"] and reply[0].get("generation"):
        from backend.packages.agents.investigation.planner import interpret

        c.execute(
            interpretations.insert().values(
                **identity(row, reply[0]),
                data=(plan or {}).get("meaning") or interpret(reply[0], d["result"]),
            )
        )
