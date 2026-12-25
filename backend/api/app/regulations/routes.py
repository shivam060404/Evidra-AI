from fastapi import Depends, HTTPException, Query

from backend.packages.retrieval.clauses import lookup

from ..core.http import access, api, auth


@api.get("/cases/{cid}/regulations/{locator}")
def clause(
    cid: str,
    locator: str,
    q: str = Query(default="", max_length=100),
    ctx=Depends(auth),
):
    row = access(ctx, cid)
    if ctx[3] == "borrower":
        raise HTTPException(403)
    scoped = next(
        (rule for rule in row["data"].get("rules", []) if rule.get("id") == locator),
        None,
    )
    if not scoped:
        raise HTTPException(404, "No applicable source")
    result = lookup(locator, q, ctx[0])
    if (
        not result
        or result["version"] != scoped["version"]
        or result["summary"] != scoped["summary"]
    ):
        raise HTTPException(404, "Source unavailable for this version")
    return scoped
