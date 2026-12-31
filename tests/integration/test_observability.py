import json
import logging
import re

from conftest import drain, opened, post


def test_trace_crosses_queue_without_case_data(client, caplog):
    path, row = opened(client)
    caplog.set_level(logging.INFO, logger="evidra.stages")
    client.headers["X-Trace-Id"] = "untrusted"
    response = post(client, path + "/investigations", version=row["version"])
    trace = response.headers["X-Trace-Id"]
    assert re.fullmatch("[0-9a-f]{32}", trace)
    drain()
    records = [
        json.loads(r.message) for r in caplog.records if r.name == "evidra.stages"
    ]
    from backend.api.app.core.settings import cfg

    expected = ["http", "projection", "worker"] if cfg.v2_shadow else ["http", "worker"]
    assert [item["stage"] for item in records] == expected
    if cfg.v2_shadow:
        assert records[1]["outcome"] == "created"
    assert all(
        item["trace_id"] == trace and item["duration_ms"] >= 0 for item in records
    )
    assert records[-1]["outcome"] == "done"
    assert records[-1]["queue_ms"] >= 0
    for value in ("untrusted", row["id"], row["data"]["loan"], client.cookies["fs"]):
        assert value not in json.dumps(records)


def test_health_identity_is_allowlisted(client, monkeypatch):
    monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", "a" * 40)
    monkeypatch.setenv("RAILWAY_DEPLOYMENT_ID", "private-value")
    response = client.get("http://testserver/health")
    assert response.json() == {
        "mode": "replay",
        "revision": "a" * 40,
        "deployment": None,
    }


def test_run_manifest_is_redacted(monkeypatch):
    from infrastructure.monitoring.manifest import manifest

    monkeypatch.setenv("SARVAM_API_KEY", "never-log-this")
    result = manifest()
    assert result["schema_head"] == "011"
    assert result["provider_mode"] == "replay"
    assert result["python_packages"]["ruff"] in (None, "0.17.8")
    assert result["rule_version"] == "2026-10-01"
    assert "never-log-this" not in json.dumps(result)


def test_rejected_request_trace_and_switch(client, caplog, monkeypatch):
    from backend.api.app.core.settings import cfg

    caplog.set_level(logging.INFO, logger="evidra.stages")
    response = client.post("cases", headers={"origin": "https://other.invalid"})
    assert response.status_code == 403
    entry = json.loads(
        next(r.message for r in caplog.records if r.name == "evidra.stages")
    )
    assert (
        entry["status"] == 403 and entry["trace_id"] == response.headers["X-Trace-Id"]
    )
    caplog.clear()
    monkeypatch.setattr(cfg, "stage_timings", False)
    opened(client)
    assert not any(r.name == "evidra.stages" for r in caplog.records)


def test_session_limit_within_one_window(monkeypatch):
    from starlette.requests import Request

    from backend.api.app.core import limits

    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/session",
            "headers": [],
            "client": ("testclient", 123),
        }
    )
    monkeypatch.setattr(limits, "monotonic", lambda: 1)
    assert all(limits.allowed(request) for _ in range(90))
    assert not limits.allowed(request)
    monkeypatch.setattr(limits, "monotonic", lambda: 61)
    assert limits.allowed(request)
