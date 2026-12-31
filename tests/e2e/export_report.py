"""Run the synthetic remediation path with a temporary database and export its report."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory


def export():
    with TemporaryDirectory() as directory:
        os.environ.update(
            DATABASE_URL="sqlite:///" + directory + "/demo.db",
            MODE="replay",
            ACCESS_MODE="demo",
            S3_ENDPOINT="",
            ORIGIN="http://localhost:3000",
        )
        from fastapi.testclient import TestClient

        from backend.api.app.core.db import uid
        from backend.api.app.main import app
        from backend.packages.integrations import storage
        from backend.worker.worker import tick

        storage.local_objects = Path(directory)
        from alembic import command as migrations
        from alembic.config import Config

        migrations.upgrade(Config("alembic.ini"), "head")
        with TestClient(app, base_url="http://testserver/api/v1/") as x:
            x.headers.update({"x-role": "analyst", "x-bank": "Aster Bank"})

            def post(path, **data):
                res = x.post(path, headers={"Idempotency-Key": uid()}, json=data)
                res.raise_for_status()
                return res.json()

            post("session")
            cid = post("cases", variant="disputed")["id"]
            path = "cases/" + cid

            def command(route, **data):
                row = x.get(path).json()
                post(route, version=row["version"], **data)
                for _ in range(24):
                    if not tick():
                        break
                return x.get(path).json()

            command(path + "/documents")
            row = command(path + "/investigations")
            x.headers["x-role"] = "borrower"
            command(
                "investigations/" + row["data"]["run"] + "/clarifications",
                case=cid,
                text="मुझे ₹9,55,000 मिले। मैंने बीमा की सहमति नहीं दी।",
                language="hi-IN",
                confirmed=True,
            )
            x.headers["x-role"] = "analyst"
            row = command(
                path + "/proposals",
                kind="adjustment",
                allocations={"fee": "10000.00"},
                fault="timeout",
            )
            action = row["data"]["actions"][0]
            x.headers["x-role"] = "reviewer"
            row = command(
                "approvals/" + action["id"] + "/decisions",
                case=cid,
                digest=action["digest"],
                decision="approve",
                reason="Synthetic reviewer authorizes only the fee variance for the sandbox exercise.",
            )
            if row["data"]["actions"][0]["status"] != "verified":
                raise RuntimeError("Unverified outcome")
            for finding, outcome, reason in [
                (
                    "fee",
                    "verified_correction",
                    "Read-back confirms the INR 10,000 fee difference.",
                ),
                (
                    "insurance",
                    "open_escalation",
                    "The premium deduction is documented. Obtain independent lender authorization evidence.",
                ),
            ]:
                row = command(
                    f"findings/{finding}/dispositions",
                    case=cid,
                    snapshot=row["data"]["snapshot"],
                    facts=row["data"]["finding_options"][finding]["facts"],
                    outcome=outcome,
                    reason=reason,
                )
            report = x.get(path + "/report?version=" + str(row["version"]))
            report.raise_for_status()
            if row["status"] != "Review" or "965000.00" not in report.text:
                raise RuntimeError("Report incomplete")
            Path("docs/SAMPLE_REPORT.html").write_bytes(report.content)


if __name__ == "__main__":
    export()
