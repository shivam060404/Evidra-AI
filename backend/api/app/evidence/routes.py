from fastapi import Depends, HTTPException
from pydantic import Field

from backend.packages.ai_gateway.schemas.documents import normalize

from ..core.db import save, uid
from ..core.http import Edit, access, api, auth, write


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
        if (
            d.get("busy")
            or d.get("failed_investigation")
            or row["status"] in ("Executing", "Reconciling")
            or any(x["status"] in ("unknown", "exception") for x in d["actions"])
        ):
            raise HTTPException(409, "Reconcile operation first")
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
        for x in d["actions"]:
            if x["status"] in ("pending", "approved"):
                x["status"] = "invalidated"
        for key in (
            "snapshot",
            "result",
            "question",
            "explanation",
            "rules",
            "suggestion",
            "closure",
            "checkpoint",
            "recommendation",
            "review_note",
            "asked",
            "next",
        ):
            d.pop(key, None)
        d["owner"] = "analyst"
        d["change"] = f"{body.kind}.{body.field} {f['value']} → {val}"
        row["status"] = "Investigating"
        save(c, row, a, "Evidence corrected", field=d["change"])
        return dict(id=cid)

    return write(ctx, cid, body, ["analyst"], apply)
