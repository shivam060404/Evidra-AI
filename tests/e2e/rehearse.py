"""Local synthetic restore drill. Run from the root with python -m tests.e2e.rehearse."""

import os
import secrets
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

from datasets.replacement import agreement


def configuration(catalog):
    # Never import the operator's project, .env, provider or database settings.
    env = {
        key: os.environ[key] for key in ("HOME", "PATH", "TMPDIR") if key in os.environ
    }
    env.update(
        COMPOSE_PROJECT_NAME="evidra-drill-" + secrets.token_hex(6),
        CATALOG_PATH=str(catalog.resolve()),
        DRILL_DB="postgres",
        BUCKET="synthetic",
        MODE="replay",
        V2_SHADOW="true",
        LIVE_REQUESTS_PER_DAY="0",
        LIVE_PAGES_PER_DAY="0",
    )
    for key in ("APP_PASSWORD", "WORKER_PASSWORD", "S3_PASSWORD", "POSTGRES_PASSWORD"):
        env[key] = secrets.token_hex(24)
    return env


class Drill:
    def __init__(self, catalog):
        self.env = configuration(catalog)

    def compose(self, *args, data=None):
        return subprocess.run(
            [
                "docker",
                "compose",
                "--env-file",
                os.devnull,
                "-f",
                "docker-compose.yml",
                "-f",
                "infrastructure/docker/rehearsal.yml",
                *args,
            ],
            check=True,
            env=self.env,
            input=data,
            stdout=subprocess.PIPE,
            timeout=480,
        ).stdout

    def execute(self, service, *args, data=None):
        return self.compose("exec", "-T", service, *args, data=data)

    def sql(self, query):
        return (
            self.execute(
                "db",
                "psql",
                "-U",
                "postgres",
                "-d",
                self.env["DRILL_DB"],
                "-Atc",
                query,
            )
            .decode()
            .strip()
        )

    def start(self, client):
        self.compose(
            "up",
            "--no-deps",
            "--no-build",
            "-d",
            "--wait",
            "--wait-timeout",
            "90",
            "api",
            "worker",
        )
        address = self.compose("port", "api", "8000").decode().strip()
        assert address.startswith("127.0.0.1:")
        client.base_url = "http://" + address + "/api/v1/"
        health = client.get("http://" + address + "/health").raise_for_status().json()
        assert (
            health["mode"] == "replay"
            and health["revision"] == self.env["EVIDRA_REVISION"]
        )
        self.execute(
            "worker",
            "python",
            "-c",
            "from backend.worker.health import worker_ready; assert worker_ready()",
        )
        self.execute(
            "api",
            "python",
            "-c",
            "import os; assert os.statvfs('datasets/synthetic_replacements').f_flag & os.ST_RDONLY",
        )
        for service in ("api", "worker"):
            self.execute(
                service,
                "python",
                "-c",
                """
import sys
from sqlalchemy import text
from backend.api.app.core.db import engine
from backend.api.app.core.settings import cfg
assert cfg.mode == "replay" and not cfg.sarvam_key.get_secret_value()
assert cfg.live_requests_per_day == cfg.live_pages_per_day == 0
assert cfg.bucket == sys.argv[2] and cfg.s3_endpoint == "http://store:9000"
assert cfg.fee_adjustments == (sys.argv[3] == "true")
assert cfg.planner_mode == sys.argv[4]
with engine.connect() as connection:
    assert connection.scalar(text("select current_database()")) == sys.argv[1]
""",
                self.env["DRILL_DB"],
                self.env["BUCKET"],
                self.env.get("FEE_ADJUSTMENTS", "true"),
                self.env.get("PLANNER_MODE", "active"),
            )
        assert self.sql("select version_num from alembic_version") == "011"

    def restore(self):
        self.compose("stop", "api", "worker")
        dump = self.execute("db", "pg_dump", "-Fc", "-U", "postgres", "postgres")
        self.execute("db", "createdb", "-U", "postgres", "restored")
        self.execute(
            "db",
            "pg_restore",
            "-U",
            "postgres",
            "--single-transaction",
            "-d",
            "restored",
            data=dump,
        )
        # No writer is running. Restore objects to a separate bucket and check every byte.
        print(
            self.compose(
                "run",
                "--rm",
                "--no-deps",
                "-T",
                "api",
                "python",
                "-c",
                """
from backend.packages.integrations.storage import client, store
s, railway = client()
assert not railway
s.create_bucket(Bucket='restored')
count = 0
for page in s.get_paginator('list_objects_v2').paginate(Bucket='synthetic'):
    for obj in page.get('Contents', []):
        key = obj['Key']
        raw = store(key)
        s.put_object(Bucket='restored', Key=key, Body=raw)
        with s.get_object(Bucket='restored', Key=key)['Body'] as stream:
            assert stream.read() == raw
        count += 1
assert count >= 6
print(count, 'objects restored')
""",
            )
            .decode()
            .strip()
        )
        self.env.update(DRILL_DB="restored", BUCKET="restored")

    def check_local(self):
        endpoint = subprocess.check_output(
            ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
            env=self.env,
            text=True,
        ).strip()
        if not endpoint.startswith(("unix://", "npipe://")):
            raise RuntimeError("This drill requires a local Docker socket")

    def run(self, x):
        self.compose("build", "api")
        image = self.env["COMPOSE_PROJECT_NAME"] + "-backend"
        digest = (
            subprocess.check_output(
                ["docker", "image", "inspect", "-f", "{{.Id}}", image], env=self.env
            )
            .decode()
            .strip()
        )
        print("Local image", digest)
        self.env["EVIDRA_REVISION"] = digest.removeprefix("sha256:")[:40]
        self.compose("up", "-d", "--wait", "db", "store")
        self.compose("run", "--rm", "--no-deps", "-T", "migrate")
        self.start(x)
        session = x.post("session").raise_for_status().json()
        assert session["mode"] == "replay" and not session.get("private")
        tenant = self.sql("select id from organizations where name='Aster Bank'")
        assert len(tenant) == 32
        print(
            self.execute("api", "python", "tests/integration/check_commands.py")
            .decode()
            .strip()
        )
        self.env.update(V2_WORKSPACE=tenant, V2_ADMISSIONS="true")
        self.start(x)
        path = "cases/" + post(x, "cases", variant="disputed")["id"]
        post(x, path + "/documents", version=1)
        r = wait(
            x,
            path,
            lambda d: (
                len(d["docs"]) == 6
                and all(doc["status"] == "ready" for doc in d["docs"].values())
            ),
        )
        assert "agreement" in r["data"]["replacement_kinds"]
        post(x, path + "/investigations", version=r["version"])
        r = wait(x, path, lambda d: d.get("question"))
        run = r["data"]["run"]
        projection = x.get(path + "/projection-status").raise_for_status().json()
        assert projection["matched"] and projection["engine"] == "v2"
        assert self.sql("select count(distinct engine_version) from cases") == "2"
        self.env.update(V2_ADMISSIONS="false")
        self.restore()
        self.start(x)
        assert self.sql("select current_database()") == "restored"
        assert x.get(path).raise_for_status().json() == r
        fresh = post(x, "cases", variant="clean")
        assert (
            x.get("cases/" + fresh["id"]).raise_for_status().json()["engine_version"]
            == "v1"
        )
        print(
            "V2 wait restored with new admissions disabled. Fresh case assigned to V1."
        )
        for doc in r["data"]["docs"].values():
            assert (
                x.get("documents/" + doc["id"] + "/file")
                .raise_for_status()
                .content.startswith(b"%PDF")
            )
        for service, role in (("api", "appuser"), ("worker", "workeruser")):
            print(
                self.execute(
                    service,
                    "env",
                    "PYTHONPATH=.",
                    "python",
                    "tests/integration/check_postgres.py",
                    role,
                )
                .decode()
                .strip()
            )
        x.headers["x-role"] = "borrower"
        post(
            x,
            "investigations/" + run + "/clarifications",
            case=r["id"],
            version=r["version"],
            text="मैंने अनुमति नहीं दी।",
            language="hi-IN",
            confirmed=True,
        )
        x.headers["x-role"] = "analyst"
        r = wait(x, path, lambda d: d.get("plan", {}).get("selected") == "lender")
        assert r["data"]["run"] == run and r["status"] == "Review"
        self.compose("stop", "worker")
        post(
            x,
            path + "/actions",
            kind="adjustment",
            fault="timeout",
            version=r["version"],
        )
        x.headers["x-role"] = "reviewer"
        r = x.get(path).raise_for_status().json()
        a = r["data"]["actions"][0]
        post(
            x,
            "approvals/" + a["id"] + "/decisions",
            case=r["id"],
            decision="approve",
            digest=a["digest"],
            reason="Synthetic drill decision",
            version=r["version"],
        )
        print(
            self.compose(
                "run",
                "--no-deps",
                "-T",
                "--rm",
                "worker",
                "python",
                "-m",
                "tests.integration.check_dispatch",
            )
            .decode()
            .strip()
        )
        assert x.get(path).json()["data"]["actions"][0]["status"] == "unknown"
        key = self.sql("select id from sandbox_operations")
        assert key and len(key.splitlines()) == 1
        self.env.update(FEE_ADJUSTMENTS="false", PLANNER_MODE="off")
        self.start(x)
        r = wait(x, path, lambda d: d["actions"][0]["status"] == "verified")
        assert r["data"]["actions"][0]["verification"]["total"] == "965000.00"
        assert self.sql("select id from sandbox_operations") == key
        assert (
            self.sql(
                "select operation from sandbox_transactions where operation not like 'original:%'"
            )
            == key
        )
        print(
            "Restored wait resumed. One lost response reconciled under dispatch freeze."
        )


def post(client, path, **body):
    return (
        client.post(path, json=body, headers={"Idempotency-Key": secrets.token_hex(16)})
        .raise_for_status()
        .json()
    )


def wait(client, path, predicate):
    until = time.monotonic() + 60
    while time.monotonic() < until:
        row = client.get(path).raise_for_status().json()
        if predicate(row["data"]):
            return row
        time.sleep(0.5)
    raise TimeoutError("Case transition did not complete")


def main():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    Path(".data").mkdir(exist_ok=True)
    with (
        tempfile.TemporaryDirectory(dir=".data") as folder,
        httpx.Client(
            headers={"x-bank": "Aster Bank", "x-role": "analyst"},
            trust_env=False,
            timeout=20,
        ) as client,
    ):
        catalog = Path(folder) / "catalog"
        agreement(catalog)
        drill = Drill(catalog)
        drill.check_local()
        try:
            drill.run(client)
        finally:
            drill.compose("down", "--volumes", "--rmi", "local")


if __name__ == "__main__":
    main()
