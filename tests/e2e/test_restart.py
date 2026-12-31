import subprocess
import sys

from conftest import investigated, post

from backend.api.app.core.db import engine


def restart():
    engine.dispose()
    subprocess.run(
        [
            sys.executable,
            "-c",
            "from backend.worker.worker import tick\nwhile tick():pass",
        ],
        check=True,
        timeout=40,
    )


def test_restart_and_lost_reply(client):
    x = client
    p, r = investigated(x)
    x.headers["x-role"] = "borrower"
    run = x.get(p).json()["data"]["run"]
    assert (
        post(
            x,
            "investigations/" + run + "/clarifications",
            case=r["id"],
            version=r["version"],
            text="मैंने अनुमति नहीं दी।",
            language="hi-IN",
            confirmed=True,
        ).status_code
        == 202
    )
    restart()
    x.headers["x-role"] = "analyst"
    row = x.get(p).json()
    assert row["data"]["run"] == run and row["status"] == "Review"
    assert (
        post(
            x,
            p + "/actions",
            kind="adjustment",
            fault="timeout",
            version=row["version"],
        ).status_code
        == 200
    )
    x.headers["x-role"] = "reviewer"
    row = x.get(p).json()
    a = row["data"]["actions"][0]
    assert (
        post(
            x,
            "approvals/" + a["id"] + "/decisions",
            case=row["id"],
            decision="approve",
            digest=a["digest"],
            reason="Reviewed both charges",
            version=row["version"],
        ).status_code
        == 200
    )
    subprocess.run(
        [
            sys.executable,
            "-c",
            "from backend.worker.worker import tick;assert tick() and tick()",
        ],
        check=True,
        timeout=40,
    )
    assert x.get(p).json()["data"]["actions"][0]["status"] == "unknown"
    restart()
    row = x.get(p).json()
    assert (
        row["status"] == "Review" and row["data"]["actions"][0]["status"] == "verified"
    )
    assert len(row["data"]["actions"][0]["verification"]["entries"]) == 2
