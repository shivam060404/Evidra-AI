import json

from fastapi import Depends, HTTPException, Response

from ..core.db import events, select
from ..core.http import access, api, auth


@api.get("/cases/{cid}/events")
def stream(cid: str, after: int = 0, ctx=Depends(auth)):
    access(ctx, cid)
    c, t, _a, role, req = ctx
    if role == "borrower":
        raise HTTPException(403)
    last = req.headers.get("last-event-id") or "0"
    if not last.isdecimal() or len(last) > 18:
        raise HTTPException(422, "Invalid event cursor")
    cursor = max(after, int(last))
    rows = c.execute(
        select(events)
        .where(events.c.tenant == t, events.c.cid == cid, events.c.seq > cursor)
        .order_by(events.c.seq)
    ).mappings()
    return Response(
        "".join(f"id: {r.seq}\ndata: {json.dumps(dict(r))}\n\n" for r in rows),
        media_type="text/event-stream",
    )


@api.get("/workspace/changes")
@api.get("/cases/{cid}/changes")
def changes(cid: str = "", after: str = "", ctx=Depends(auth)):
    """Cursor hints never grant access. Compare the complete visible revision set."""
    from hashlib import sha256

    from ..cases.routes import detail, portfolio_view, queue
    from ..core.db import cases, participants

    c, t, actor, role, _ = ctx
    revisions = dict(
        c.execute(
            select(cases.c.id, cases.c.version)
            .join(participants)
            .where(cases.c.tenant == t, participants.c.actor == actor)
            .order_by(cases.c.id)
        ).all()
    )
    if cid and cid not in revisions:
        raise HTTPException(404, "Case unavailable")
    scope = sha256(json.dumps([t, actor, role, cid]).encode()).hexdigest()
    vector = sha256(json.dumps(revisions).encode()).hexdigest()
    version = revisions.get(cid, 0)
    cursor = f"{scope}.{vector}.{version}"
    if after == cursor:
        return Response(status_code=204)
    fields = after.split(".", 2)
    valid = (
        len(fields) == 3
        and fields[0] == scope
        and len(fields[1]) == 64
        and fields[2].isascii()
        and fields[2].isdigit()
        and len(fields[2]) <= 12
        and int(fields[2]) <= version
    )
    previous = int(fields[2]) if valid else 0
    result = {"cursor": cursor, "resync": not valid}
    if not cid:
        result["list"] = queue(ctx)
        if role != "borrower":
            result["portfolio"] = portfolio_view(ctx)
    else:
        result["row"] = detail(cid, ctx)
        if role != "borrower":
            rows = c.execute(
                select(events.c.seq, events.c.transition, events.c.at)
                .where(
                    events.c.tenant == t,
                    events.c.cid == cid,
                    events.c.version > previous,
                    events.c.version <= version,
                )
                .order_by(events.c.seq.desc())
            )
            result["events"] = [dict(r._mapping) for r in rows]
    return result
