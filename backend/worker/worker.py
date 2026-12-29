import json
import logging
import os
import signal
import time
from threading import Event

import httpx
from dotenv import dotenv_values

# Select the worker role before importing the module that creates the SQLAlchemy engine.
if __name__ == "__main__":
    worker_url = os.environ.get("WORKER_DATABASE_URL")
    if "DATABASE_URL" not in os.environ and worker_url is None:
        worker_url = dotenv_values(".env").get("WORKER_DATABASE_URL")
    if worker_url:
        os.environ["DATABASE_URL"] = worker_url

from backend.api.app.core.budget import ProviderBudgetExhausted
from backend.api.app.core.db import bind, cases, engine, jobs, org, save, select
from backend.api.app.core.settings import cfg
from backend.packages.ai_gateway.sarvam.errors import explain

from .health import PULSE
from .tasks.execute import execute
from .tasks.extract import Pending, ProviderExtractionFailed, extract
from .tasks.investigate import commit, run


def next_job():
    with engine.begin() as c:
        for t in c.scalars(select(org.c.id)):
            bind(c, t)
            q = (
                select(jobs)
                .where(
                    jobs.c.tenant == t,
                    jobs.c.status.in_(["pending", "leased"]),
                    jobs.c.until <= time.time(),
                )
                .order_by(jobs.c.until)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            job = c.execute(q).mappings().first()
            if job:
                claimed = c.execute(
                    jobs.update()
                    .where(
                        jobs.c.id == job.id,
                        jobs.c.tenant == t,
                        jobs.c.tries == job.tries,
                        jobs.c.until <= time.time(),
                    )
                    .values(
                        status="leased", tries=job.tries + 1, until=time.time() + 180
                    )
                )
                if claimed.rowcount == 1:
                    return job


def case_row(c, j, *, lock=False):
    q = select(cases).where(cases.c.id == j.cid, cases.c.tenant == j.tenant)
    return dict(c.execute(q.with_for_update() if lock else q).mappings().one())


def prepare(j):
    if j.kind not in ("extract", "investigate"):
        return None
    with engine.begin() as c:
        bind(c, j.tenant)
        row = case_row(c, j)
    data = row["data"]
    if data.get("mode", "replay") != cfg.mode:
        raise ValueError("Worker and case modes differ")
    if j.kind == "extract":
        if data["docs"][j.data["kind_name"]]["id"] != j.data["doc"]:
            raise ValueError("Stale source")
        return extract(row, j.data)
    if data.get("busy") != j.id:
        raise ValueError("Obsolete investigation")
    return run(row, j.data)


def apply_result(c, row, j, result):
    if j.kind == "investigate":
        if row["version"] != result["version"] or row["data"].get("busy") != j.id:
            raise ValueError("Evidence changed while investigating")
        row.update(result)
        return commit(c, row)
    if j.kind == "extract":
        kind = j.data["kind_name"]
        doc = row["data"]["docs"][kind]
        if doc["id"] != j.data["doc"] or doc["status"] not in (
            "queued",
            "processing",
            "validating",
        ):
            raise ValueError("Obsolete document")
        if isinstance(result, Pending):
            status = "processing" if result.payload["phase"] == "poll" else "validating"
            if doc["status"] == status:
                return None
            doc["status"] = status
            return f"{kind.title()} {status}"
        for field in result.get("fields", {}).values():
            field["version"] = doc.get("version", 1)
        doc.update(result)
        return kind.title() + " processed"
    if j.kind in ("admit", "dispatch", "verify"):
        return execute(c, row, j)
    raise ValueError("Unknown job")


def record_failure(c, j, where, exc):
    errors = j.data.get("errors", 0) + 1
    permanent = (
        isinstance(exc, httpx.HTTPStatusError)
        and 400 <= exc.response.status_code < 500
        and exc.response.status_code not in (408, 429)
    )
    final = (
        permanent
        or errors >= 3
        or isinstance(exc, (TimeoutError, ValueError, ProviderBudgetExhausted))
    )
    delay = 2 ** min(errors, 5)
    if isinstance(exc, httpx.HTTPStatusError):
        retry = exc.response.headers.get("Retry-After", "")
        if retry.isdigit() and len(retry) < 7:
            delay = max(delay, int(retry))
    logging.error(
        json.dumps(
            dict(
                job=j.id,
                phase=j.data.get("phase", j.kind),
                error=type(exc).__name__,
                attempt=errors,
                terminal=final,
            )
        )
    )
    c.execute(
        jobs.update()
        .where(where)
        .values(
            status="failed" if final else "pending",
            data=dict(j.data, errors=errors),
            until=time.time() + delay,
        )
    )
    if not final:
        return
    row = case_row(c, j, lock=True)
    data = row["data"]
    if j.kind == "extract":
        doc = data["docs"][j.data["kind_name"]]
        if doc["id"] != j.data["doc"] or doc["status"] in ("ready", "review", "failed"):
            return
        doc.update(status="failed", failed_job=j.id)
        if isinstance(exc, ProviderExtractionFailed):
            doc["retryable"] = False
            doc["error"] = (
                "Provider job finished unsuccessfully. Replace the source with an approved synthetic PDF."
            )

    if j.kind == "investigate":
        if data.get("busy") != j.id:
            return
        data["failed_investigation"] = j.id
        data.pop("busy", None)
        data["owner"] = "analyst"
    if j.kind in ("admit", "dispatch", "verify"):
        action = next((x for x in data["actions"] if x["id"] == j.data["action"]), None)
        if not action or action["status"] in ("invalidated", "verified", "failed"):
            return
        action.pop("recovery_pending", None)
        if j.kind == "admit" and action["status"] == "approved":
            action["status"] = "failed"
        else:
            action["status"] = "unknown"
            action["manual_review"] = True
        row["status"] = "Review"
        data["owner"] = "reviewer"
    data["error"] = j.kind + " failed • manual review required"
    if isinstance(exc, ProviderBudgetExhausted):
        data["error"] += " · Daily Sarvam request limit reached"
    if isinstance(exc, httpx.HTTPError):
        data["error"] += " · " + explain(exc)
    save(c, row, "worker", "Job failed", job=j.id)


def finish(j, result=None, failure=None):
    with engine.begin() as c:
        bind(c, j.tenant)
        where = (
            (jobs.c.id == j.id)
            & (jobs.c.tenant == j.tenant)
            & (jobs.c.tries == j.tries + 1)
            & (jobs.c.status == "leased")
        )
        # The monotonically increasing claim count fences out abandoned workers.
        if not c.scalar(
            select(jobs.c.id).where(where, jobs.c.until > time.time()).with_for_update()
        ):
            return
        if failure is not None:
            record_failure(c, j, where, failure)
            return
        try:
            with c.begin_nested():
                row = case_row(c, j, lock=True)
                label = apply_result(c, row, j, result)
                if label:
                    save(c, row, "worker", label, job=j.id)
                values = dict(status="done")
                if isinstance(result, Pending):
                    values = dict(
                        status="pending",
                        until=time.time() + result.delay,
                        data=result.payload,
                    )
                c.execute(jobs.update().where(where).values(**values))
        except Exception as exc:
            record_failure(c, j, where, exc)


def tick():
    j = next_job()
    if not j:
        return False
    started = time.monotonic()
    try:
        result = prepare(j)
    except Exception as exc:
        finish(j, failure=exc)
    else:
        finish(j, result)
        logging.info(
            json.dumps(
                dict(
                    job=j.id,
                    kind=j.kind,
                    phase=j.data.get("phase", j.kind),
                    duration_ms=round((time.monotonic() - started) * 1000),
                )
            )
        )
    return True


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    stopped = Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stopped.set())
    while not stopped.is_set():
        worked = tick()
        PULSE.touch()
        if not worked:
            stopped.wait(1)
