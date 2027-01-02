import logging
import time

from fastapi import FastAPI, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from backend.worker.health import worker_ready

from .approvals import routes as approvals  # noqa: F401
from .audit import insights  # noqa: F401
from .audit import routes as audit  # noqa: F401
from .auth import routes as sessions  # noqa: F401
from .cases import routes as cases  # noqa: F401
from .core import telemetry
from .core.db import engine, org, select
from .core.http import api
from .core.limits import allowed, category, shared_allowed
from .core.settings import cfg
from .documents import routes as documents  # noqa: F401
from .evidence import routes as evidence  # noqa: F401
from .investigations import routes as investigations  # noqa: F401
from .regulations import routes as regulations  # noqa: F401
from .reports import routes as reports  # noqa: F401
from .verification import routes as verification  # noqa: F401
from .voice import routes as voice  # noqa: F401

app = FastAPI()
# Uvicorn routes API logs to stderr. The worker uses its own root handler.
provider_logger = logging.getLogger("evidra.sarvam")
if logging.getLogger("uvicorn.error").isEnabledFor(logging.INFO):
    provider_logger.parent = logging.getLogger("uvicorn.error")
    telemetry.logger.parent = provider_logger.parent


@app.middleware("http")
async def guard(req: Request, call_next):
    if req.method != "POST":
        return await guarded(req, call_next)
    token = telemetry.start_trace()
    started = time.monotonic()
    status = 500
    try:
        res = await guarded(req, call_next)
        status = res.status_code
        res.headers["X-Trace-Id"] = telemetry.trace_id.get()
        return res
    finally:
        telemetry.stage("http", started, status=status)
        telemetry.trace_id.reset(token)


async def guarded(req, call_next):
    if not allowed(req):
        return Response(status_code=429, headers={"Retry-After": "60"})
    if int(req.headers.get("content-length") or 0) > 1600000:
        return Response(status_code=413)
    if req.method == "POST" and req.headers.get("origin", cfg.origin) != cfg.origin:
        return Response(status_code=403)
    if (
        req.method == "POST"
        and cfg.shared_http_limits
        and not await run_in_threadpool(shared_allowed, category(req.url.path))
    ):
        return Response(status_code=429, headers={"Retry-After": "60"})
    res = await call_next(req)
    res.headers["Cache-Control"] = "private, no-store"
    res.headers["X-Content-Type-Options"] = "nosniff"
    return res


@app.get("/health")
def health():
    if cfg.require_worker_ready and not worker_ready():
        raise HTTPException(503, "Worker unavailable")
    with engine.connect() as c:
        c.execute(select(org.c.id).limit(1))
    return {"mode": cfg.mode, **telemetry.identity()}


app.include_router(api)
