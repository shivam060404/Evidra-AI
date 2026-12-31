from fastapi import Depends, HTTPException, Response

from ..core.db import reports, select
from ..core.http import access, api, auth
from .render import render


@api.get("/cases/{cid}/report")
def download(cid: str, version: int, ctx=Depends(auth)):
    access(ctx, cid)
    c, t, _, role, _ = ctx
    d = c.scalar(
        select(reports.c.data).where(
            reports.c.tenant == t, reports.c.cid == cid, reports.c.version == version
        )
    )
    if not d:
        raise HTTPException(404, "No report for this version")
    from .manifest import restore

    html = render(restore(c, t, cid, d), role, version)
    return Response(
        html,
        media_type="text/html",
        headers={
            "Content-Disposition": f'attachment; filename="case-{version}.html"',
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
        },
    )
