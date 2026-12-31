"""Verify the two generated release bundles through a disposable private live workspace."""

import argparse
import json
import time
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx

from backend.packages.ai_gateway.schemas.documents import normalize, read_source
from datasets.generate import titles

EXPECTED = {
    "clean": ("5400.00", "0.00", []),
    "disputed": ("8000.75", "999.75", ["rate", "months", "schedule", "residual"]),
}


def post(client, path, **body):
    return client.post(path, json=body, headers={"Idempotency-Key": uuid4().hex})


def case_state(client, path):
    return client.get(path).raise_for_status().json()


def wait_for(client, path, ready):
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        row = case_state(client, path)
        if error := row["data"].get("error"):
            raise RuntimeError(error)
        if ready(row):
            return row
        time.sleep(2)
    raise TimeoutError("Case status did not advance within five minutes")


def verify_case(client, fixtures, variant, receipt):
    initial = post(client, "cases", variant=variant).raise_for_status().json()
    path = "cases/" + initial["id"]
    receipt["case"] = initial["id"]
    started = time.monotonic()
    post(client, path + "/documents", version=initial["version"]).raise_for_status()
    extracted = wait_for(
        client,
        path,
        lambda r: (
            len(r["data"]["docs"]) == 6
            and all(
                doc["status"] in ("ready", "review")
                for doc in r["data"]["docs"].values()
            )
        ),
    )
    receipt["extraction_seconds"] = round(time.monotonic() - started, 3)
    assert extracted["data"]["mode"] == "live"
    receipt["documents"] = {}
    for kind, doc in extracted["data"]["docs"].items():
        original = (fixtures / variant / f"{kind}.pdf").read_bytes()
        downloaded = client.get(f"documents/{doc['id']}/file").raise_for_status()
        assert downloaded.content == original, kind
        assert doc["status"] == "ready" and doc["mode"] == "live", kind
        source, lines = read_source(original, kind)
        assert set(doc["fields"]) == set(source), kind
        for name, value in source.items():
            field = doc["fields"][name]
            assert field["value"] == normalize(name, value), (kind, name)
            assert (
                field["text"] == f"{name.title()}: {value}" and field["text"] in lines
            )
            assert field["page"] == field["version"] == 1 and field["confidence"] > 0
        assert doc["usage"]["pages_succeeded"] == 1
        receipt["documents"][kind] = {
            "fields_verified": len(source),
            "usage": doc["usage"],
            "worker_elapsed_ms": doc["elapsed_ms"],
        }
    assert set(receipt["documents"]) == set(titles)

    started = time.monotonic()
    post(
        client, path + "/investigations", version=extracted["version"]
    ).raise_for_status()
    reviewed = wait_for(
        client, path, lambda r: r["status"] in ("Review", "AwaitingEvidence")
    )
    receipt["investigation_seconds"] = round(time.monotonic() - started, 3)
    data = reviewed["data"]
    receipt["suggestion"] = data["suggestion"]
    receipt["result"] = data["result"]
    assert data["suggestion"]["model"] == "sarvam-105b"
    assert data["suggestion"]["tool"] == "inspect"
    if variant == "disputed" and data.get("planner_mode") == "active":
        assert reviewed["status"] == "AwaitingEvidence" and data["question"] in (
            "terms",
            "receipt",
        )
    else:
        assert reviewed["status"] == "Review" and not data.get("question")
    result = data["result"]
    assert (result["deductions"], result["residual"], result["findings"]) == EXPECTED[
        variant
    ]
    assert result["review"] == "0.00"
    linked = {
        source
        for link in result["links"]
        if link["relation"] == "contradicts"
        for source in link["facts"]
    }
    cited = set(data["suggestion"]["evidence"])
    assert cited <= linked and (not linked or cited)
    if variant == "disputed":
        assert "adjustment" not in data.get("available_actions", [])
    else:
        assert data["available_actions"] == []
    blocked = post(
        client, path + "/actions", version=reviewed["version"], kind="adjustment"
    )
    receipt["unsupported_adjustment_status"] = blocked.status_code
    assert blocked.status_code == 409
    assert case_state(client, path)["data"]["actions"] == []
    receipt["verified"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("invitations", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    origin = urlsplit(args.origin)
    if origin.scheme != "https" and origin.hostname not in ("localhost", "127.0.0.1"):
        parser.error("A remote workspace requires HTTPS")
    for variant in EXPECTED:
        for kind in titles:
            if not (args.fixtures / variant / f"{kind}.pdf").is_file():
                parser.error(f"Missing {variant}/{kind}.pdf")
    invite = json.loads(args.invitations.read_text())["invites"]["analyst"]
    manifest = {
        "mode": "live",
        "origin": args.origin,
        "cases": {},
        "credit_consumption": None,
    }
    with args.output.open("x") as out:
        try:
            with httpx.Client(
                base_url=args.origin.rstrip("/") + "/api/v1/", timeout=30
            ) as client:
                status = post(client, "session").raise_for_status().json()
                if not status.get("private") or status.get("mode") != "live":
                    raise RuntimeError("This test requires a private live workspace")
                info = (
                    post(client, "session/login", invitation=invite)
                    .raise_for_status()
                    .json()
                )
                assert info["role"] == "analyst" and info["mode"] == "live"
                for variant in EXPECTED:
                    receipt = manifest["cases"][variant] = {}
                    verify_case(client, args.fixtures, variant, receipt)
        except (AssertionError, RuntimeError, TimeoutError, httpx.HTTPError) as exc:
            manifest["status"] = "failed"
            manifest["error"] = (
                str(exc)
                if isinstance(exc, (RuntimeError, TimeoutError))
                else type(exc).__name__
            )
            raise
        else:
            manifest["status"] = "verified"
        finally:
            json.dump(manifest, out, indent=2, ensure_ascii=False)
            out.write("\n")


if __name__ == "__main__":
    main()
