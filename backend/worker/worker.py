import json
import logging
import os
import signal
import time
from threading import Event, Thread

import httpx
from dotenv import dotenv_values

# Select the worker role before importing the module that creates the SQLAlchemy engine.
if __name__ == "__main__":
    worker_url = os.environ.get("WORKER_DATABASE_URL")
    if "DATABASE_URL" not in os.environ and worker_url is None:
        worker_url = dotenv_values(".env").get("WORKER_DATABASE_URL")
    if worker_url:
        os.environ["DATABASE_URL"] = worker_url

from backend.api.app.core import telemetry
from backend.api.app.core.budget import ProviderBudgetExhausted, provider_scope
from backend.api.app.core.db import (
    bind,
    cases,
    dispatch,
    engine,
    jobs,
    save,
    select,
    steps,
)
from backend.api.app.core.ownership import eligible
from backend.api.app.core.settings import cfg
from backend.api.app.evidence.revision import shadow_snapshot
from backend.packages.ai_gateway.sarvam.errors import explain

from .health import heartbeat
from .scheduler import LEASE, MAX_RUNTIME, RESERVE, active, renew, schedule
from .tasks.execute import execute
from .tasks.extract import Pending, ProviderExtractionFailed, extract
from .tasks.investigate import commit, run


def next_job():
    return schedule()


class BillingPaused(ValueError):
    pass


class UncertainProviderResult(ValueError):
    """The previous worker may have submitted a billable request."""


def extraction_identity(j):
    # Increment the contracts when changing supported fields or value normalization.
    p = j.data
    return {
        "document": p["doc"],
        "checksum": p["checksum"],
        "actor": p["actor"],
        "kind": p["kind_name"],
        "format": p.get("format", "pdf"),
        "schema": 2 if cfg.v2_layout else 1,
        "normalization": 1,
        "mode": cfg.mode,
        "model": cfg.extraction_revision if cfg.mode == "live" else "local-parser-2",
    }


def prepare(j, *, cutoff=None):
    if j.kind not in ("extract", "investigate"):
        return None
    stage = j.data.get("phase", j.kind)
    if stage == "poll":
        stage += str(j.data.get("polls", 0))
    key = {"tenant": j.tenant, "cid": j.cid, "job": j.id, "stage": stage}
    with engine.begin() as c:
        bind(c, j.tenant)
        payload = c.scalar(select(jobs.c.data).where(active(j)).with_for_update())
        if payload is None:
            raise TimeoutError("Expired lease")
        cached = c.scalar(select(steps.c.data).filter_by(**key))
        if j.kind == "extract":
            identity = extraction_identity(j)
            if cached and cached.get("identity") != identity:
                raise UncertainProviderResult()
            previous = payload.get("previous_job")
            if not cached and previous and identity["model"]:
                prior = c.scalar(
                    select(steps.c.data).filter_by(**dict(key, job=previous))
                )
                if (
                    prior
                    and prior.get("identity") == identity
                    and prior.get("output", {}).get("status") == "ready"
                ):
                    row = case_row(c, j)["data"]
                    if (
                        row.get("mode", "replay") == cfg.mode
                        and row["docs"][identity["kind"]]["id"] == identity["document"]
                    ):
                        cached = prior
                        c.execute(
                            steps.insert().values(
                                **key,
                                claim=j.tries + 1,
                                accepted=time.time(),
                                data=dict(prior, reused_from=previous),
                            )
                        )
        if cached:
            return (
                Pending(**cached["pending"])
                if "pending" in cached
                else cached["output"]
            )
        if (
            cfg.mode == "live"
            and not payload.get("resume")
            and c.scalar(select(dispatch.c.billing).filter_by(tenant=j.tenant))
            == "paused"
        ):
            raise BillingPaused()
        if payload.get("in_flight"):
            raise UncertainProviderResult()
        if payload.get("abandoned", 0) >= 3:
            raise TimeoutError("Claim recovery exhausted")
        if cfg.mode == "live" and (
            stage == "extract" or (stage == "investigate" and not payload.get("resume"))
        ):
            c.execute(
                jobs.update()
                .where(active(j))
                .values(data=dict(payload, in_flight=True))
            )
    with provider_scope(j.tenant):
        result = compute(j)
    if cutoff is not None and time.time() > cutoff:
        raise (
            UncertainProviderResult()
            if cfg.mode == "live"
            else TimeoutError("Operation deadline")
        )
    output = (
        {"pending": {"payload": result.payload, "delay": result.delay}}
        if isinstance(result, Pending)
        else {"output": result}
    )
    if j.kind == "extract":
        output["identity"] = identity
    with engine.begin() as c:
        bind(c, j.tenant)
        if not c.scalar(select(jobs.c.id).where(active(j)).with_for_update()):
            raise TimeoutError("Stale output")
        c.execute(
            steps.insert().values(
                **key, claim=j.tries + 1, accepted=time.time(), data=output
            )
        )
    return result


def guarded(j):
    deadline = time.time() + MAX_RUNTIME
    stop = Event()

    def keep():
        while not stop.wait(LEASE / 3):
            if not renew(j, deadline):
                break

    thread = Thread(target=keep, daemon=True)
    thread.start()
    try:
        if j.data.get("abandoned", 0) >= 3 and j.kind not in ("extract", "investigate"):
            raise TimeoutError("Claim recovery exhausted")
        return prepare(j, cutoff=deadline - RESERVE)
    finally:
        stop.set()
        thread.join(timeout=2)


def case_row(c, j, *, lock=False):
    q = select(cases).where(
        cases.c.id == j.cid,
        cases.c.tenant == j.tenant,
        eligible(cases),
        cases.c.engine_version == j.data.get("engine_version", "v1"),
    )
    return dict(c.execute(q.with_for_update() if lock else q).mappings().one())


def compute(j):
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
        if any(row[k] != result[k] for k in ("engine_version", "tenant", "id")):
            raise ValueError("Investigation changed case ownership")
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
    logging.getLogger("evidra.worker").error(
        json.dumps(
            {
                "job": j.id,
                "trace_id": telemetry.trace_id.get(),
                "phase": j.data.get("phase", j.kind),
                "error": type(exc).__name__,
                "attempt": errors,
                "terminal": final,
            }
        )
    )
    payload = dict(j.data, errors=errors)
    if isinstance(exc, (UncertainProviderResult, httpx.ReadTimeout)) or isinstance(
        exc.__cause__, httpx.TransportError
    ):
        payload["external_state"] = "uncertain"
    if isinstance(exc, BillingPaused):
        payload["external_state"] = "billing_paused"
    if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 402:
        c.execute(
            dispatch.update()
            .where(dispatch.c.tenant == j.tenant)
            .values(billing="paused")
        )
        payload["external_state"] = "billing_paused"
        logging.getLogger("evidra.worker").critical(
            "Provider billing paused for job %s. Operator review required.", j.id
        )
    c.execute(
        jobs.update()
        .where(where)
        .values(
            status="failed" if final else "pending",
            data=payload,
            until=time.time() + min(delay, 900),
        )
    )
    if not final:
        return "retry"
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
    if payload.get("external_state"):
        data["owner"] = "analyst"
        data["error"] += " · " + payload["external_state"].replace("_", " ")
    if isinstance(exc, ProviderBudgetExhausted):
        data["error"] += " · Daily Sarvam request limit reached"
    if isinstance(exc, httpx.HTTPError):
        data["error"] += " · " + explain(exc)
    save(c, row, "worker", "Job failed", job=j.id)


def finish(j, result=None, failure=None):
    with engine.begin() as c:
        bind(c, j.tenant)
        where = active(j)
        # The monotonically increasing claim count fences out abandoned workers.
        if not c.scalar(select(jobs.c.id).where(where).with_for_update()):
            return "stale"
        if failure is not None:
            return record_failure(c, j, where, failure) or "failed"
        try:
            with c.begin_nested():
                row = case_row(c, j, lock=True)
                label = apply_result(c, row, j, result)
                if label:
                    save(c, row, "worker", label, job=j.id)
                if j.kind == "investigate" and (
                    cfg.v2_shadow or row["engine_version"] == "v2"
                ):
                    shadow_snapshot(c, row)
                values = {"status": "done"}
                if isinstance(result, Pending):
                    values = {
                        "status": "pending",
                        "until": time.time() + result.delay,
                        "data": dict(
                            result.payload, engine_version=row["engine_version"]
                        ),
                    }
                c.execute(jobs.update().where(where).values(**values))
            return values["status"]
        except Exception as exc:  # noqa: BLE001 - recover after savepoint rollback
            return record_failure(c, j, where, exc) or "failed"


def tick():
    j = schedule(timers=True)
    if j is True:
        return True
    if not j:
        return False
    token = telemetry.start_trace(j.data.get("trace_id"))
    started = time.monotonic()
    queued = j.until or j.data.get("enqueued_at")
    queue_ms = max(0, round((time.time() - queued) * 1000)) if queued else None
    outcome = "commit_error"
    try:
        try:
            result = guarded(j)
        except Exception as exc:  # noqa: BLE001 - isolate job failures and persist retry state
            outcome = finish(j, failure=exc)
        else:
            outcome = finish(j, result)
    finally:
        telemetry.stage(
            "worker",
            started,
            job=j.id,
            kind=j.kind,
            phase=j.data.get("phase", j.kind),
            attempt=j.tries + 1,
            queue_ms=queue_ms,
            outcome=outcome,
        )
        telemetry.trace_id.reset(token)
    return True


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    stopped = Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stopped.set())
    progress = [time.monotonic() + MAX_RUNTIME + RESERVE]
    Thread(target=heartbeat, args=(stopped, progress), daemon=True).start()
    from backend.api.app.documents.staging import sweep

    cleanup = 0
    while not stopped.is_set():
        if time.monotonic() >= cleanup:
            sweep()
            cleanup = time.monotonic() + 60
        worked = tick()
        progress[0] = time.monotonic() + MAX_RUNTIME + RESERVE
        if not worked:
            stopped.wait(1)
