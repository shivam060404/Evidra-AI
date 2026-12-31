import atexit
import json
import logging
import time
from time import monotonic
from urllib.parse import quote
from uuid import uuid4

import httpx

from backend.api.app.core.budget import reserve_provider_request
from backend.api.app.core.settings import cfg
from backend.api.app.core.telemetry import trace_id

pool = httpx.Client(
    limits=httpx.Limits(
        max_connections=8, max_keepalive_connections=4, keepalive_expiry=30
    ),
    follow_redirects=False,
)
atexit.register(pool.close)


def call(path, method="POST", *, idempotency_key=None, request_timeout=20, **kwargs):
    key = cfg.sarvam_key.get_secret_value().strip()
    if cfg.mode != "live" or not key:
        raise RuntimeError("Live Sarvam is disabled")
    headers = (
        {"Authorization": f"Bearer {key}"}
        if path.startswith("/v2")
        else {"api-subscription-key": key}
    )
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    operation = path.rsplit("/", 1)[-1]
    for attempt in range(3):
        reserve_provider_request()
        started = monotonic()
        response = None
        try:
            response = pool.request(
                method,
                "https://api.sarvam.ai" + path,
                headers=headers,
                timeout=request_timeout,
                follow_redirects=False,
                **kwargs,
            )
        finally:
            logging.getLogger("evidra.sarvam").info(
                "%s",
                json.dumps(
                    {
                        "event": "sarvam_request",
                        "trace_id": trace_id.get(),
                        "operation": operation,
                        "attempt": attempt + 1,
                        "status": response.status_code
                        if response is not None
                        else None,
                        "elapsed_ms": round((monotonic() - started) * 1000),
                    }
                ),
            )
        if response.status_code != 429 and (
            method != "GET" or response.status_code < 500
        ):
            break
        if attempt < 2:
            delay = response.headers.get("Retry-After", "")
            if delay.isdigit() and int(delay) > 15:
                break
            time.sleep(int(delay) if delay.isdigit() else 2**attempt)
    response.raise_for_status()
    return response.json()


def submit(pdf, keys, *, operation, source_format="pdf"):
    from backend.packages.ai_gateway.schemas.intake import MEDIA_TYPES

    schema = {
        "type": "object",
        "properties": {
            k: {
                "type": "string",
                "description": f"Exact printed {k} including punctuation",
            }
            for k in keys
        },
    }
    job = call(
        "/doc-ai/v1/job/extract",
        idempotency_key=operation,
        files={"file": (f"source.{source_format}", pdf, MEDIA_TYPES[source_format])},
        data={"schema": json.dumps(schema), "language": "en-IN"},
    )
    ref = job["job_id"]
    if not isinstance(ref, str) or not ref or len(ref) > 256 or ref in (".", ".."):
        raise ValueError("Invalid provider reference")
    return ref


def status(ref):
    response = call("/doc-ai/v1/job/" + quote(ref, safe="") + "/status", "GET")
    if response.get("job_id", ref) != ref:
        raise ValueError("Provider job mismatch")
    return response["status"]


def results(ref):
    response = call("/doc-ai/v1/job/" + quote(ref, safe="") + "/results", "GET")
    if response.get("job_id", ref) != ref:
        raise ValueError("Provider job mismatch")
    return response


TERMINAL_FAILURES = {"failed", "partially_completed", "rejected"}


def extract(pdf, keys, *, operation=None):
    """Blocking adapter for the standalone diagnostic only."""
    ref = submit(pdf, keys, operation=operation or uuid4().hex)
    for _ in range(18):
        state = status(ref)
        if state == "completed":
            return results(ref)
        if state in TERMINAL_FAILURES:
            raise ValueError("Incomplete extraction")
        time.sleep(3)
    raise TimeoutError()


def hypothesize(context):
    from backend.packages.agents.evidence.tools import Inspection

    schema = Inspection.model_json_schema()
    for field, values in [
        ("hypotheses", context.get("options")),
        ("evidence", context.get("ids")),
    ]:
        if values:
            schema["properties"][field]["items"]["enum"] = list(dict.fromkeys(values))
            schema["properties"][field]["minItems"] = 1
    if context.get("steps"):
        schema["properties"]["next"]["enum"] = context["steps"]
    schema["properties"]["evidence"]["maxItems"] = 25
    tool = {
        "type": "function",
        "function": {
            "name": "inspect",
            "description": "Inspect case facts supporting competing hypotheses and identify the next evidence request.",
            "parameters": schema,
        },
    }
    res = call(
        "/v2/chat/completions",
        request_timeout=60,
        json={
            "model": "sarvam-105b",
            "tools": [tool],
            "tool_choice": {"type": "function", "function": {"name": "inspect"}},
            "reasoning_effort": "low",
            "max_tokens": 2048,
            "parallel_tool_calls": False,
            "messages": [
                {
                    "role": "system",
                    "content": "Call inspect with keys hypotheses (nonempty subset of options), evidence (subset of ids), next (one of steps). For each selected hypothesis cite its eligible IDs only. For the authorization step select authorization needs verification and cite the premium deduction. Deductions never prove consent. Suggest explanations, never authorize actions.",
                },
                {"role": "user", "content": json.dumps(context)},
            ],
        },
    )
    calls = res["choices"][0]["message"]["tool_calls"]
    if len(calls) != 1 or calls[0]["function"]["name"] != "inspect":
        raise ValueError("Unauthorized tool")
    return json.loads(calls[0]["function"]["arguments"]), res.get("usage", {})


def transcribe(audio, language, container="webm"):
    types = {"webm": "audio/webm", "mp4": "audio/mp4", "ogg": "audio/ogg"}
    return call(
        "/speech-to-text",
        files={"file": ("recording." + container, audio, types[container])},
        data={"model": "saaras:v4", "mode": "transcribe", "language_code": language},
    )["transcript"]


def speak(text, language):
    return call(
        "/text-to-speech",
        json={"model": "bulbul:v4-flash", "text": text, "language_code": language},
    )["audios"][0]
