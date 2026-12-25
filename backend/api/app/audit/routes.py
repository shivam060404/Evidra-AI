import json

from fastapi import Depends, HTTPException, Response

from ..core.db import events, select
from ..core.http import access, api, auth


@api.get("/cases/{cid}/events")
def stream(cid: str, after: int = 0, ctx=Depends(auth)):
    access(ctx, cid)
    c, t, a, role, req = ctx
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
