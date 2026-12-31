from hashlib import sha256
from pathlib import Path

from fastapi import Depends, HTTPException, Request, Response
from pydantic import Field
from pypdf.errors import PyPdfError

from backend.packages.ai_gateway.schemas.documents import read_source
from backend.packages.ai_gateway.schemas.intake import MEDIA_TYPES, approved_bytes
from backend.packages.integrations.storage import store
from datasets.generate import root, titles

from ..core.budget import reserve
from ..core.db import documents, enqueue, jobs, save, select
from ..core.http import Edit, access, api, auth, session, write
from ..core.settings import cfg
from ..evidence.revision import ensure_editable, invalidate
from .staging import staged_write


@api.post("/cases/{cid}/documents", status_code=202)
def upload(cid: str, body: Edit, req: Request):
    def add(c, row, a, batch):
        d = row["data"]
        if d["docs"]:
            return {"id": cid, "jobs": d["jobs"]}
        files = {
            kind: (root / d["variant"] / f"{kind}.pdf").read_bytes() for kind in titles
        }
        keys = batch.prepare(files)
        reserve(c, len(titles))
        d["mode"] = cfg.mode
        d["jobs"] = []
        for kind in titles:
            pdf = files[kind]
            key = keys[kind]
            checksum = sha256(pdf).hexdigest()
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
            d["docs"][kind] = {"id": key, "status": "queued"}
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
        return {"id": cid, "jobs": d["jobs"]}

    return staged_write(req, cid, body, ["analyst"], add)


def locate(ctx, key):
    c, t, a, role, _ = ctx
    cid = c.scalar(
        select(documents.c.cid).where(documents.c.tenant == t, documents.c.id == key)
    )
    row = access(ctx, cid)
    data = row["data"]
    attachment = data.get("borrower_attachments", {}).get(key)
    if attachment and (role != "borrower" or attachment["actor"] == a):
        return attachment
    if role == "borrower":
        raise HTTPException(403)
    for doc in data["docs"].values():
        if doc["id"] == key:
            return doc
    if key in data.get("document_history", {}):
        return data["document_history"][key]
    raise HTTPException(404, "Document unavailable")


@api.get("/documents/{key}/extraction")
def fields(key: str, ctx=Depends(auth)):
    return locate(ctx, key)


@api.get("/documents/{key}/file")
def file(key: str, req: Request):
    with session(req) as ctx:
        identity = ctx[1:4]
        doc = locate(ctx, key)
        checksum = ctx[0].scalar(
            select(documents.c.checksum).filter_by(tenant=ctx[1], id=key)
        )
    pdf = store(key)
    with session(req) as ctx:
        if ctx[1:4] != identity or locate(ctx, key) != doc:
            raise HTTPException(409, "Document changed during retrieval")
    if sha256(pdf).hexdigest() != checksum:
        raise HTTPException(409, "Original document integrity check failed")
    media = doc.get("format", "pdf")
    headers = (
        {"Content-Disposition": f'attachment; filename="evidence.{media}"'}
        if doc.get("origin") == "reported"
        else {}
    )
    return Response(pdf, media_type=MEDIA_TYPES[media], headers=headers)


@api.post("/cases/{cid}/documents/retry", status_code=202)
def retry(cid: str, body: Edit, ctx=Depends(auth)):
    """Replay only failed extraction commands with their original provider keys."""

    def recover(c, row, actor):
        d = row["data"]
        if d.get("mode", "replay") != cfg.mode or d.get("snapshot") or d.get("busy"):
            raise HTTPException(409, "The case is not eligible for extraction retry")
        failed = [
            doc
            for doc in d["docs"].values()
            if doc["status"] == "failed" and doc.get("retryable", True)
        ]
        if not failed:
            raise HTTPException(
                409, "No retryable extractions. Replace terminal sources."
            )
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
            previous.update(errors=0, polls=0, previous_job=doc["failed_job"])
            ids.append(enqueue(c, row, "extract", **previous))
            doc["status"] = "queued"
            doc.pop("failed_job")
        d["jobs"].extend(ids)
        d.pop("error", None)
        save(c, row, actor, "Failed extractions requeued", jobs=ids)
        return {"id": cid, "jobs": ids}

    return write(ctx, cid, body, ["analyst"], recover)


# A local operator mounts trusted synthetic samples. The browser cannot add to this catalog.
replacement_catalog = Path("datasets/synthetic_replacements")


class Replacement(Edit):
    kind: str
    pdf: str = Field(min_length=1, max_length=1_400_000)


@api.post("/cases/{cid}/documents/replacement")
def replace_document(cid: str, body: Replacement, req: Request):
    def replace(c, row, actor, batch):
        d = row["data"]
        ensure_editable(row)
        old = d["docs"].get(body.kind)
        if body.kind not in titles or not old:
            raise HTTPException(404, "Document type unavailable")
        if old["status"] not in {"ready", "review", "failed"}:
            raise HTTPException(409, "Wait for the current extraction")
        pdf, source_format = approved_bytes(
            body.pdf, replacement_catalog / d["loan"] / body.kind
        )
        reason = "File is outside the operator-approved synthetic catalog"
        if source_format == "pdf":
            try:
                source = read_source(pdf, body.kind)
            except (PyPdfError, ValueError, TypeError):
                source = None
            if (
                source
                and source[0]["loan"] == d["loan"]
                and source[0]["currency"] == "INR"
            ):
                reason = ""
            else:
                reason = "Unsupported source format, loan reference or currency"
        elif source_format:
            reason = ""
        if reason:
            d["replacement_notice"] = reason
            # Persist metadata only. Untrusted bytes never go to storage, display or Sarvam.
            save(
                c,
                row,
                actor,
                "Replacement quarantined",
                kind=body.kind,
                reason=reason,
                checksum=sha256(pdf).hexdigest() if pdf else None,
            )
            return {"id": cid, "status": "quarantined", "reason": reason}

        checksum = sha256(pdf).hexdigest()
        prior = c.scalar(
            select(documents.c.id).where(
                documents.c.tenant == row["tenant"],
                documents.c.cid == cid,
                documents.c.checksum == checksum,
            )
        )
        if prior:
            return {"id": cid, "status": "duplicate", "document": prior}

        d.pop("replacement_notice", None)
        key = batch.prepare({body.kind: pdf})[body.kind]
        reserve(c, 1)
        version = old.get("version", 1) + 1
        c.execute(
            documents.insert().values(
                tenant=row["tenant"],
                cid=cid,
                id=key,
                kind=body.kind,
                actor=actor,
                checksum=checksum,
                data={
                    "version": version,
                    "supersedes": old["id"],
                    "format": source_format,
                },
            )
        )
        d.setdefault("document_history", {})[old["id"]] = old
        d["docs"][body.kind] = {
            "id": key,
            "status": "queued",
            "version": version,
            "supersedes": old["id"],
            "format": source_format,
        }
        job = enqueue(
            c,
            row,
            "extract",
            doc=key,
            kind_name=body.kind,
            checksum=checksum,
            actor=actor,
            format=source_format,
        )
        d.setdefault("jobs", []).append(job)
        lender = [
            r for r in d.get("internal_requests", []) if r["question"] == "lender"
        ]
        invalidate(row, f"{body.kind} replaced with source version {version}")
        if body.kind == "agreement" and lender:
            d["internal_requests"] = lender
        if not any(doc["status"] == "failed" for doc in d["docs"].values()):
            d.pop("error", None)
        save(
            c,
            row,
            actor,
            "Document replacement registered",
            document=key,
            supersedes=old["id"],
            job=job,
        )
        return {"id": cid, "status": "queued", "document": key, "job": job}

    return staged_write(req, cid, body, ["analyst"], replace)
