from hashlib import sha256

from fastapi import Depends, HTTPException, Response

from backend.packages.integrations.storage import store
from datasets.generate import root, titles

from ..core.budget import reserve
from ..core.db import documents, enqueue, jobs, save, select, uid
from ..core.http import Edit, access, api, auth, write
from ..core.settings import cfg


@api.post("/cases/{cid}/documents", status_code=202)
def upload(cid: str, body: Edit, ctx=Depends(auth)):
    def add(c, row, a):
        d = row["data"]
        if d["docs"]:
            return dict(id=cid, jobs=d["jobs"])
        reserve(c, len(titles))
        d["mode"] = cfg.mode
        d["jobs"] = []
        for kind in titles:
            pdf = (root / d["variant"] / f"{kind}.pdf").read_bytes()
            key = uid()
            checksum = sha256(pdf).hexdigest()
            store(key, pdf)
            c.execute(
                documents.insert().values(
                    tenant=row["tenant"],
                    cid=cid,
                    id=key,
                    kind=kind,
                    actor=a,
                    checksum=checksum,
                    data={"version": 1},
                )
            )
            d["docs"][kind] = dict(id=key, status="queued")
            d["jobs"].append(
                enqueue(
                    c,
                    row,
                    "extract",
                    doc=key,
                    kind_name=kind,
                    checksum=checksum,
                    actor=a,
                )
            )
        row["status"] = "Investigating"
        save(c, row, a, "Documents registered", jobs=d["jobs"])
        return dict(id=cid, jobs=d["jobs"])

    return write(ctx, cid, body, ["analyst"], add)


def locate(ctx, key):
    c, t, a, role, _ = ctx
    cid = c.scalar(
        select(documents.c.cid).where(documents.c.tenant == t, documents.c.id == key)
    )
    row = access(ctx, cid)
    if role == "borrower":
        raise HTTPException(403)
    return next(v for v in row["data"]["docs"].values() if v["id"] == key)


@api.get("/documents/{key}/extraction")
def fields(key: str, ctx=Depends(auth)):
    return locate(ctx, key)


@api.get("/documents/{key}/file")
def file(key: str, ctx=Depends(auth)):
    locate(ctx, key)
    c, tenant, *_ = ctx
    checksum = c.scalar(
        select(documents.c.checksum).where(
            documents.c.tenant == tenant, documents.c.id == key
        )
    )
    pdf = store(key)
    if sha256(pdf).hexdigest() != checksum:
        raise HTTPException(409, "Original document integrity check failed")
    return Response(pdf, media_type="application/pdf")


@api.post("/cases/{cid}/documents/retry", status_code=202)
def retry(cid: str, body: Edit, ctx=Depends(auth)):
    """Replay only failed extraction commands with their original provider keys."""

    def recover(c, row, actor):
        d = row["data"]
        if d.get("mode", "replay") != cfg.mode or d.get("snapshot") or d.get("busy"):
            raise HTTPException(409, "The case is not eligible for extraction retry")
        failed = [doc for doc in d["docs"].values() if doc["status"] == "failed"]
        if not failed:
            raise HTTPException(409, "No failed extractions")
        ids = []
        for doc in failed:
            previous = c.scalar(
                select(jobs.c.data).where(
                    jobs.c.tenant == row["tenant"],
                    jobs.c.cid == cid,
                    jobs.c.id == doc["failed_job"],
                    jobs.c.kind == "extract",
                    jobs.c.status == "failed",
                )
            )
            if not previous or previous["doc"] != doc["id"]:
                raise HTTPException(409, "Missing failed job")
            previous.update(errors=0, polls=0)
            ids.append(enqueue(c, row, "extract", **previous))
            doc["status"] = "queued"
            doc.pop("failed_job")
        d["jobs"].extend(ids)
        d.pop("error", None)
        save(c, row, actor, "Failed extractions requeued", jobs=ids)
        return dict(id=cid, jobs=ids)

    return write(ctx, cid, body, ["analyst"], recover)
