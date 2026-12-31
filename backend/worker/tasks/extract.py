"""One provider stage per lease. No SQL connection is held during external I/O."""

import time
from dataclasses import dataclass
from hashlib import sha256
from subprocess import SubprocessError

from backend.api.app.core.settings import cfg
from backend.packages.ai_gateway.sarvam import client
from backend.packages.ai_gateway.schemas.documents import (
    parse,
    read_lines,
    read_source,
)
from backend.packages.ai_gateway.schemas.intake import image_text
from backend.packages.integrations.storage import store


class ProviderExtractionFailed(ValueError):
    """A terminal provider job cannot be recovered by polling it again."""


@dataclass(frozen=True)
class Pending:
    payload: dict
    delay: int


def original(p):
    pdf = store(p["doc"])
    if sha256(pdf).hexdigest() != p["checksum"]:
        raise ValueError("Source checksum changed")
    return pdf


def extract(row, p):
    source_format = p.get("format", "pdf")
    try:
        return extract_source(row, p, source_format)
    except (OSError, ValueError, SubprocessError) as exc:
        if source_format == "pdf" or isinstance(exc, ProviderExtractionFailed):
            raise
        return {
            "status": "review",
            "fields": {},
            "mode": cfg.mode,
            "error": "Image could not be corroborated. Review the original scan.",
        }


def extract_source(row, p, source_format):
    kind = p["kind_name"]
    if cfg.mode == "replay":
        return parse(
            original(p),
            kind,
            row["data"]["loan"],
            p["doc"],
            p["actor"],
            source_format=source_format,
        )
    phase = p.get("phase", "submit")
    if phase == "submit":
        pdf = original(p)
        source = (
            read_source(pdf, kind)
            if source_format == "pdf"
            else read_lines(image_text(pdf, source_format), kind)
        )
        if (
            source is None
            or source[0]["loan"] != row["data"]["loan"]
            or source[0]["currency"] != "INR"
        ):
            return {"status": "review", "fields": {}, "mode": "live"}
        started = time.time()
        if source_format == "pdf":
            ref = client.submit(pdf, source[0].keys(), operation=p["doc"])
        else:
            ref = client.submit(
                pdf,
                source[0].keys(),
                operation=p["doc"],
                source_format=source_format,
            )
        return Pending(
            dict(p, phase="poll", ref=ref, started=started, polls=0, errors=0), 2
        )
    if phase == "poll":
        state = client.status(p["ref"])
        if state in client.TERMINAL_FAILURES:
            raise ProviderExtractionFailed("Provider rejected or failed the extraction")
        if state == "completed":
            return Pending(dict(p, phase="results", errors=0), 0)
        polls = p["polls"] + 1
        if polls >= 30:
            raise TimeoutError("Polling window exhausted")
        return Pending(dict(p, polls=polls, errors=0), min(10, 2 + polls))
    if phase != "results":
        raise ValueError("Invalid extraction phase")
    result = parse(
        original(p),
        kind,
        row["data"]["loan"],
        p["doc"],
        p["actor"],
        source_format=source_format,
        provider=lambda *_args, **_kwargs: client.results(p["ref"]),
    )
    result["elapsed_ms"] = max(0, round((time.time() - p["started"]) * 1000))
    return result
