from contextlib import ExitStack

import pytest
from conftest import drain, investigated, post
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.api.app.auth.provision import provision
from backend.api.app.core.budget import reserve
from backend.api.app.core.db import budgets, engine, meta, select
from backend.api.app.core.settings import Settings, cfg
from backend.api.app.main import app


@pytest.fixture
def pilot(monkeypatch):
    meta.create_all(engine)
    monkeypatch.setattr(cfg, "access_mode", "private")
    with engine.begin() as c:
        project = provision(c)
    with ExitStack() as stack:
        callers = {}
        for role, code in project["invites"].items():
            x = stack.enter_context(
                TestClient(app, base_url="http://testserver/api/v1/")
            )
            assert x.get("cases").status_code == 401
            assert post(x, "session/login", invitation=code).json()["role"] == role
            assert post(x, "session/login", invitation=code).status_code == 401
            callers[role] = x
        yield project["workspace"], callers


def test_pilot_separation(pilot):
    _, users = pilot
    analyst, borrower, reviewer = [
        users[k] for k in ("analyst", "borrower", "reviewer")
    ]
    p, row = investigated(analyst)
    assert analyst.get(p, headers={"x-role": "reviewer"}).status_code == 403
    assert borrower.get(p + "/evidence").status_code == 403
    assert post(borrower, "session?reset=true").status_code == 403
    run = row["data"]["run"]
    assert (
        post(
            borrower,
            f"investigations/{run}/clarifications",
            case=row["id"],
            version=row["version"],
            language="en-IN",
            text="No consent supplied",
            confirmed=True,
        ).status_code
        == 202
    )
    drain()
    row = analyst.get(p).json()
    assert (
        post(
            analyst, p + "/actions", version=row["version"], kind="adjustment"
        ).status_code
        == 200
    )
    row = reviewer.get(p).json()
    x = row["data"]["actions"][0]
    args = {
        "case": row["id"],
        "version": row["version"],
        "digest": x["digest"],
        "decision": "approve",
        "reason": "Sample review decision",
    }
    path = "approvals/" + x["id"] + "/decisions"
    assert post(analyst, path, **args).status_code == 403
    assert post(reviewer, path, **args).status_code == 200
    drain()
    assert reviewer.get(p).json()["data"]["actions"][0]["status"] == "verified"
    cookie = reviewer.cookies.get("fs")
    reviewer.post("session/logout")
    reviewer.cookies.set("fs", cookie)
    assert reviewer.get(p).status_code == 401


def test_private_workspace_rotation(pilot):
    t, users = pilot
    with engine.begin() as c:
        second = provision(c)
        new = provision(c, t)
    reviewer = users["reviewer"]
    assert reviewer.get("cases").status_code == 401
    assert (
        post(
            reviewer, "session/login", invitation=new["invites"]["analyst"]
        ).status_code
        == 200
    )
    cid = post(reviewer, "cases").json()["id"]
    other = users["analyst"]
    assert (
        post(
            other, "session/login", invitation=second["invites"]["analyst"]
        ).status_code
        == 200
    )
    assert other.get("cases/" + cid).status_code == 404


def test_quota(monkeypatch):
    meta.create_all(engine)
    monkeypatch.setattr(cfg, "mode", "live")
    monkeypatch.setattr(cfg, "live_pages_per_day", 6)
    with engine.connect() as c, c.begin():
        c.execute(budgets.delete())
        reserve(c, 6)
        with pytest.raises(HTTPException) as blocked:
            reserve(c, 1)
        assert blocked.value.status_code == 429
        assert c.scalar(select(budgets.c.reserved)) == 6
        c.rollback()


def test_remote_profile():
    for origin, profile in [
        ("https://pilot.example", "demo"),
        ("http://pilot.example", "private"),
    ]:
        with pytest.raises(ValueError):
            Settings(origin=origin, access_mode=profile)


def test_demo_accounts_reuse_credentials_with_distinct_sessions(pilot, monkeypatch):
    from pydantic import SecretStr

    from backend.api.app.auth.identity import digest

    workspace, _ = pilot
    monkeypatch.setattr(cfg, "pilot_account_workspace", workspace)
    monkeypatch.setattr(
        cfg,
        "pilot_account_password_digests",
        {
            role: SecretStr(digest(f"test-{role}-password"))
            for role in ("analyst", "borrower", "reviewer")
        },
    )
    with TestClient(app, base_url="http://testserver/api/v1/") as x:
        for role in ("analyst", "borrower", "reviewer"):
            credentials = {
                "email": f"{role}@evidra.example",
                "password": f"test-{role}-password",
            }
            bad = {**credentials, "password": "incorrect"}
            assert post(x, "session/login/account", **bad).status_code == 401
            assert (
                post(x, "session/login/account", **credentials).json()["role"] == role
            )
            first = x.cookies.get("fs")
            assert post(x, "session/logout").status_code == 200
            assert x.get("cases").status_code == 401
            assert (
                post(x, "session/login/account", **credentials).json()["role"] == role
            )
            assert x.cookies.get("fs") != first


def test_restricted_operations(pilot):
    _, users = pilot
    for role in ("analyst", "borrower"):
        assert users[role].get("operations").status_code == 403
    _, row = investigated(users["analyst"])
    response = users["reviewer"].get("operations")
    assert response.status_code == 200 and row["id"] not in response.text
    stats = response.json()
    assert stats["waiting"] == 1 and stats["queue"] == 0 and stats["reserved"] == 0
    assert stats["pages"] is None and stats["tokens"] is None
