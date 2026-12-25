from fastapi import Depends, HTTPException
from pydantic import Field

from ..core.db import save
from ..core.http import Edit, access, api, auth, write


@api.get("/actions/{key}/verification")
def verification(key: str, case: str, ctx=Depends(auth)):
    d = access(ctx, case)["data"]
    if ctx[3] == "borrower":
        raise HTTPException(403)
    for x in d["actions"]:
        if x["id"] == key:
            return dict(status=x["status"], readback=x.get("verification"))
    raise HTTPException(404)


class Closure(Edit):
    dispositions: dict[str, str]
    reason: str = Field(min_length=5, max_length=500, pattern=r"\S")


@api.post("/cases/{cid}/closure")
def close(cid: str, body: Closure, ctx=Depends(auth)):
    def finish(c, row, a):
        d = row["data"]
        r = d.get("result")
        if (
            not r
            or r["review"] is None
            or d.get("busy")
            or set(body.dispositions) != set(r["findings"])
            or any(
                len(v.strip()) < 5 or len(v) > 500 for v in body.dispositions.values()
            )
        ):
            raise HTTPException(409, "Resolve every finding")
        if r["findings"]:
            if row["status"] != "Verified" or not any(
                x["status"] == "verified"
                and x["payload"]["snapshot"] == d["snapshot"]
                and x["payload"]["kind"] == "adjustment"
                for x in d["actions"]
            ):
                raise HTTPException(409, "Verification required")
        elif row["status"] != "Review":
            raise HTTPException(409)
        d["closure"] = dict(**body.model_dump(), reviewer=a, snapshot=d["snapshot"])
        row["status"] = "Closed"
        d["owner"] = "reviewer"
        save(c, row, a, "Disposition recorded")
        return dict(id=cid)

    return write(ctx, cid, body, ["reviewer"], finish)
