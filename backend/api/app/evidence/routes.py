from fastapi import Depends, HTTPException
from pydantic import Field

from backend.packages.ai_gateway.schemas.documents import normalize

from ..core.db import save, uid
from ..core.http import Edit, access, api, auth, write
from .revision import ensure_editable, invalidate


@api.get("/cases/{cid}/evidence")
def evidence(cid: str, ctx=Depends(auth)):
    row = access(ctx, cid)
    if ctx[3] == "borrower":
        raise HTTPException(403)
    row["data"].pop("checkpoint", None)
    return row["data"]


class Correction(Edit):
    kind: str
    field: str
    value: str
    reason: str = Field(min_length=5, max_length=300)


@api.post("/cases/{cid}/corrections")
def correct(cid: str, body: Correction, ctx=Depends(auth)):
    def apply(c, row, a):
        d = row["data"]
        ensure_editable(row)
        try:
            doc = d["docs"][body.kind]
            f = doc["fields"][body.field]
            if body.field not in ("fee", "premium", "months", "rate", "instalments"):
                raise ValueError()
            val = normalize(body.field, body.value)
        except (KeyError, ValueError):
            raise HTTPException(422, "Invalid correction")
        if val == f["value"]:
            raise HTTPException(409, "Unchanged")
        doc["fields"][body.field] = dict(
            f,
            id=uid(),
            actor=a,
            reason=body.reason,
            value=val,
            origin="reported",
            confidence=None,
            supersedes=f,
            text=None,
        )
        invalidate(row, f"{body.kind}.{body.field} {f['value']} → {val}")
        save(c, row, a, "Evidence corrected", field=d["change"])
        return dict(id=cid)

    return write(ctx, cid, body, ["analyst"], apply)
