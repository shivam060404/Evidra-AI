from hashlib import sha256
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import Field, StrictBool, field_validator

from backend.packages.agents.investigation.clarifications import current_replies

from backend.packages.ai_gateway.schemas.intake import approved_bytes
from backend.packages.integrations.storage import store

from ..documents import routes as document_routes
from ..core.db import documents, enqueue, jobs, save, select, uid
from ..core.http import Edit, access, api, auth, write
from ..core.settings import cfg


def schedule(c, row, a, resume):
    d = row["data"]
    if d.get("mode", "replay") != cfg.mode:
        raise HTTPException(409, "Restart in the original case mode")
    if not resume:
        d["run"] = uid()
    d["busy"] = enqueue(
        c,
        row,
        "investigate",
        resume=resume,
        run=d["run"],
        reviewer_resume=resume and d["question"] == "reviewer",
        source_snapshot=d.get("snapshot") if resume else None,
    )
    save(
        c,
        row,
        a,
        "Reply confirmed" if resume else "Investigation started",
        run=d["run"],
    )
    return dict(id=row["id"], run=d["run"])


@api.post("/cases/{cid}/investigations", status_code=202)
def start(cid: str, body: Edit, ctx=Depends(auth)):
    def begin(c, row, a):
        d = row["data"]
        if d.get("failed_investigation"):
            job = c.scalar(
                select(jobs.c.data).where(
                    jobs.c.id == d["failed_investigation"],
                    jobs.c.tenant == row["tenant"],
                    jobs.c.cid == cid,
                    jobs.c.kind == "investigate",
                    jobs.c.status == "failed",
                )
            )
            if not job or job["run"] != d["run"] or d.get("mode", "replay") != cfg.mode:
                raise HTTPException(409, "Cannot resume this run")
            d.pop("failed_investigation")
            d.pop("error", None)
            d["busy"] = enqueue(c, row, "investigate", **dict(job, errors=0))
            save(c, row, a, "Investigation retried", run=d["run"])
            return dict(id=cid, run=d["run"])
        if d.get("busy") or d.get("snapshot"):
            return dict(id=cid, run=d["run"])
        if len(d["docs"]) != 6 or any(
            v["status"] not in ("ready", "review") for v in d["docs"].values()
        ):
            raise HTTPException(409, "Await extraction")
        return schedule(c, row, a, False)

    return write(ctx, cid, body, ["analyst"], begin)


class Reply(Edit):
    case: str
    text: str = Field(min_length=2, max_length=500, pattern=r"\S")
    language: Literal["hi-IN", "en-IN"]
    confirmed: StrictBool
    recorded: StrictBool = False
    speech_consent: StrictBool = False
    attachment: str | None = Field(default=None, min_length=1, max_length=1_400_000)

    @field_validator("text")
    @classmethod
    def meaningful(cls, value):
        if len(value.strip()) < 2 or "\x00" in value:
            raise ValueError("Enter a reply")
        return value.strip()


@api.post("/investigations/{run}/clarifications", status_code=202)
def reply(run: str, body: Reply, ctx=Depends(auth)):
    def answer(c, row, a):
        d = row["data"]
        if not body.confirmed or (
            body.recorded and (not body.speech_consent or cfg.mode != "live")
        ):
            raise HTTPException(422, "Confirm your reply and any speech processing")
        if (
            not d.get("question")
            or row["status"] != "AwaitingEvidence"
            or current_replies(d)
            or d.get("busy")
            or run != d.get("run")
        ):
            raise HTTPException(409)
        attachment_id = None
        d.pop("attachment_notice", None)
        if body.attachment is not None:
            folder = document_routes.replacement_catalog / d["loan"] / "attachments"
            raw, fmt = approved_bytes(body.attachment, folder)
            if not fmt:
                d["attachment_notice"] = (
                    "Select a synthetic attachment approved for this case."
                )
                save(
                    c,
                    row,
                    a,
                    "Borrower attachment quarantined",
                    question=d["question"],
                    checksum=sha256(raw).hexdigest() if raw else None,
                )
                return dict(id=row["id"], run=run, status="quarantined")
            checksum = sha256(raw).hexdigest()
            prior = c.scalar(
                select(documents.c.id).where(
                    documents.c.tenant == row["tenant"],
                    documents.c.cid == row["id"],
                    documents.c.checksum == checksum,
                )
            )
            attachments = d.setdefault("borrower_attachments", {})
            if prior:
                if attachments.get(prior, {}).get("actor") != a:
                    raise HTTPException(
                        409, "Attachment is already registered as case evidence"
                    )
                attachment_id = prior
            else:
                attachment_id = uid()
                store(attachment_id, raw)
                attachment = dict(
                    id=attachment_id,
                    format=fmt,
                    actor=a,
                    origin="reported",
                    status="review",
                )
                attachments[attachment_id] = attachment
                c.execute(
                    documents.insert().values(
                        tenant=row["tenant"],
                        cid=row["id"],
                        id=attachment_id,
                        kind="borrower_attachment",
                        actor=a,
                        checksum=checksum,
                        data=attachment,
                    )
                )
        d["messages"].append(
            dict(
                **body.model_dump(exclude={"attachment"}),
                attachment_id=attachment_id,
                origin="reported",
                actor=a,
                run=run,
                question=d["question"],
                question_id=d.get("question_id"),
            )
        )
        return schedule(c, row, a, True)

    return write(ctx, body.case, body, ["borrower"], answer)


@api.get("/investigations/{run}/findings")
def findings(run: str, case: str, ctx=Depends(auth)):
    d = access(ctx, case)["data"]
    if ctx[3] == "borrower" or run != d.get("run"):
        raise HTTPException(404)
    return {k: d.get(k) for k in ("snapshot", "result", "rules", "suggestion", "next")}
