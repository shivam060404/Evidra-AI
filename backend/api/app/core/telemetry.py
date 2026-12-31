"""Only server-issued IDs and operational metadata belong in stage logs."""

import json
import logging
import os
import re
import time
from contextvars import ContextVar
from uuid import uuid4

from .settings import cfg

trace_id = ContextVar("trace_id", default=None)
logger = logging.getLogger("evidra.stages")


def identity():
    revision = os.getenv("RAILWAY_GIT_COMMIT_SHA") or os.getenv("EVIDRA_REVISION", "")
    deployment = os.getenv("RAILWAY_DEPLOYMENT_ID", "")
    return {
        "revision": revision if re.fullmatch("[0-9a-f]{40}", revision) else None,
        "deployment": deployment
        if re.fullmatch("[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", deployment)
        else None,
    }


def start_trace(value=None):
    return trace_id.set(
        value
        if isinstance(value, str) and re.fullmatch("[0-9a-f]{32}", value)
        else uuid4().hex
    )


def stage(name, started, **metadata):
    if cfg.stage_timings:
        logger.info(
            json.dumps(
                {
                    "stage": name,
                    "trace_id": trace_id.get(),
                    "mode": cfg.mode,
                    "duration_ms": round((time.monotonic() - started) * 1000, 2),
                    **identity(),
                    **metadata,
                }
            )
        )
