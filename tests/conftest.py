import os
import tempfile
from collections import OrderedDict

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    DATABASE_URL="sqlite:///" + tmp.name + "/test.db",
    MODE="replay",
    ACCESS_MODE="demo",
    SHARED_HTTP_LIMITS="false",
    STAGE_TIMINGS="true",
    LIVE_PAGES_PER_DAY="1000",
    S3_ENDPOINT="",
    ORIGIN="http://localhost:3000",
)
import pytest
from fastapi.testclient import TestClient

from backend.api.app.core.db import uid
from backend.api.app.main import app


@pytest.fixture(autouse=True)
def private_files(tmp_path, monkeypatch):
    from backend.api.app.core import limits
    from backend.packages.integrations import storage

    # TestClient uses the same host for every test. Preserve limits within each test.
    monkeypatch.setattr(limits, "windows", OrderedDict())

    monkeypatch.setattr(storage, "local_objects", tmp_path)


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture
def client():
    with TestClient(app, base_url="http://testserver/api/v1/") as x:
        x.headers.update({"x-bank": "Aster Bank", "x-role": "analyst"})
        x.post("session").raise_for_status()
        yield x


def post(x, path, **data):
    return x.post(path, json=data, headers={"Idempotency-Key": uid()})


from backend.worker.worker import tick


def drain():
    for _ in range(24):
        if not tick():
            return
    raise AssertionError("worker loop")


def opened(x, variant="disputed"):
    p = "cases/" + post(x, "cases", variant=variant).json()["id"]
    assert post(x, p + "/documents", version=1).status_code == 202
    drain()
    return p, x.get(p).json()


def investigated(x, variant="disputed"):
    p, r = opened(x, variant)
    assert post(x, p + "/investigations", version=r["version"]).status_code == 202
    drain()
    return p, x.get(p).json()


def answer(x, p, r):
    x.headers["x-role"] = "borrower"
    path = "requests/" + r["data"]["question_id"] + "/responses"
    data = {
        "case": r["id"],
        "generation": r["data"]["generation"],
        "version": r["version"],
        "language": "hi-IN",
        "text": "₹955000 मिले। मैंने सहमति नहीं दी।",
        "confirmed": True,
    }
    assert post(x, path, **data).status_code == 202
    drain()
    assert post(x, path, **data).status_code == 409
    x.headers["x-role"] = "analyst"
    return x.get(p).json()


def proposal(x, kind="adjustment", fault="normal"):
    p, r = investigated(x)
    r = answer(x, p, r)
    assert (
        post(
            x, p + "/actions", kind=kind, fault=fault, version=r["version"]
        ).status_code
        == 200
    )
    x.headers["x-role"] = "reviewer"
    r = x.get(p).json()
    action = r["data"]["actions"][-1]
    return (
        p,
        "approvals/" + action["id"] + "/decisions",
        {
            "case": r["id"],
            "digest": action["digest"],
            "version": r["version"],
            "reason": "Synthetic decision",
        },
    )
