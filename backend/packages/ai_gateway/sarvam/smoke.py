"""One synthetic KFS submission. Save only locally verified, allowlisted data."""

import json
from hashlib import sha256
from pathlib import Path

import httpx

from backend.api.app.core.settings import cfg
from backend.packages.ai_gateway.schemas.documents import parse
from datasets.generate import root

from .errors import explain, stage


def run():
    if cfg.mode != "live":
        raise ValueError("Live mode required")
    pdf = (root / "disputed/kfs.pdf").read_bytes()
    ref = "DEMO-MSME-001"
    operation = "kfs-v1-" + sha256(pdf).hexdigest()[:32]
    result = parse(pdf, "kfs", ref, operation, "smoke")
    if result["status"] != "ready" or result["fields"]["fee"]["value"] != "10000.00":
        raise ValueError("Source verification failed")
    return {
        "mode": "live",
        "service": "Document AI Extract",
        "duration_ms": result["elapsed_ms"],
        "usage": result["usage"],
        "fields": {
            k: {name: f[name] for name in ("value", "page", "text", "confidence")}
            for k, f in result["fields"].items()
        },
    }


def main():
    if cfg.mode != "live":
        raise SystemExit("Set MODE=live to run the one-page check.")
    try:
        summary = run()
    except (httpx.HTTPError, TimeoutError) as exc:
        step = stage(exc) if isinstance(exc, httpx.HTTPError) else "Job polling"
        raise SystemExit(
            f"{step} · {explain(exc)}. No verified result saved."
        ) from None
    except (KeyError, TypeError, ValueError):
        raise SystemExit(
            "Incomplete or unverified KFS response. No result saved."
        ) from None
    output = Path(".data/sarvam-kfs.json")
    output.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    print(f"Saved {output}. Check the dashboard for actual credits charged.")


if __name__ == "__main__":
    main()
