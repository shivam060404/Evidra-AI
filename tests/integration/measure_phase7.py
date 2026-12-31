"""Disposable Compose replay database only. Run with the migration container."""

import json
import os
import resource
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from math import ceil

from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.api.app.core.db import engine, uid
from backend.api.app.core.settings import cfg
from backend.api.app.main import app
from backend.worker.worker import tick


def post(x, path, **kw):
    return (
        x.post(path, json=kw, headers={"Idempotency-Key": uid()})
        .raise_for_status()
        .json()
    )


def p95(values):
    return round(sorted(values)[ceil(0.95 * len(values)) - 1], 2)


def measure():
    assert (
        os.getenv("DISPOSABLE_REPLAY") == "yes"
        and cfg.mode == "replay"
        and engine.url.host == "db"
    )
    with engine.connect() as c:
        revision = c.scalar(text("SELECT version_num FROM alembic_version"))
        assert not c.scalar(text("SELECT count(*) FROM cases"))
    with ExitStack() as stack:
        samples = []
        admissions = []
        for _ in range(20):
            x = stack.enter_context(
                TestClient(app, base_url="http://testserver/api/v1/")
            )
            x.headers.update({"x-role": "analyst", "x-bank": "Aster Bank"})
            post(x, "session")
            started = time.perf_counter()
            p = "cases/" + post(x, "cases")["id"]
            admissions.append(1000 * (time.perf_counter() - started))
            post(x, p + "/documents", version=1)
            samples.append((x, p))
        start = time.perf_counter()
        slots = int(os.getenv("SLOTS", "1"))
        assert slots in (1, 2, 4)

        def work():
            while tick():
                pass

        if slots == 1:
            work()
        else:
            with ThreadPoolExecutor(slots) as executor:
                tasks = [executor.submit(work) for _ in range(slots)]
                for task in tasks:
                    task.result()
        print(
            "batch_seconds",
            time.perf_counter() - start,
            "admission_p95_ms",
            p95(admissions),
        )
        for x, p in samples:
            docs = x.get(p).json()["data"]["docs"]
            assert len(docs) == 6 and all(d["status"] == "ready" for d in docs.values())
            assert docs["statement"]["fields"]["credit"]["value"] == "955000.00"
        with engine.connect() as c:
            spans = (
                c.execute(
                    text(
                        "SELECT max(accepted)-min(accepted) FROM accepted_steps GROUP BY tenant"
                    )
                )
                .scalars()
                .all()
            )
            print(
                "slots",
                slots,
                "p95_first_to_last_ms",
                p95([s * 1000 for s in spans]),
                "peak_kib",
                resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            )
        if slots != 1:
            return
        for x, p in samples:
            post(x, p + "/investigations", version=x.get(p).json()["version"])
        while tick():
            pass
        reads = []
        for x, p in samples:
            row = x.get(p).json()
            assert row["data"]["result"]["review"] == "35000.00"
            x.headers["x-role"] = "borrower"
            post(
                x,
                "requests/" + row["data"]["question_id"] + "/responses",
                case=row["id"],
                generation=row["data"]["generation"],
                language="hi-IN",
                version=row["version"],
                confirmed=True,
                text="₹955000 मिले। मैंने सहमति नहीं दी।",
            )
            x.headers["x-role"] = "analyst"
        while tick():
            pass
        for x, p in samples:
            assert x.get(p).json()["status"] == "Review"
            if revision == "010":
                paths = ["cases", p, p + "/events?after=999999"]
            else:
                token = x.get(p + "/changes").raise_for_status().json()["cursor"]
                paths = [p + "/changes?after=" + token]
            reads.append((x, paths))

        def cycle(item):
            x, paths = item
            start = time.perf_counter()
            results = [x.get(path) for path in paths]
            return (
                1000 * (time.perf_counter() - start),
                sum(len(r.content) for r in results),
                sum(not r.is_success for r in results),
            )

        for n in (1, 5, 20):
            start = time.process_time()
            with ThreadPoolExecutor(n) as pool:
                rows = [
                    result
                    for _ in range(200 // n)
                    for result in pool.map(cycle, reads[:n])
                ]
            print(
                json.dumps(
                    {
                        "tenants": n,
                        "cycles": len(rows),
                        "p95_ms": p95([r[0] for r in rows]),
                        "bytes": sum(r[1] for r in rows),
                        "failures": sum(r[2] for r in rows),
                        "cpu_s": round(time.process_time() - start, 2),
                        "peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    }
                )
            )
        with engine.connect() as c:
            for name in ["reports"] + ([] if revision == "010" else ["report_parts"]):
                print(
                    name,
                    c.execute(
                        text(
                            f"SELECT count(*),sum(octet_length(data::text)),sum(pg_column_size(data)) FROM {name}"
                        )
                    ).one(),
                )
            print(
                "requests",
                c.scalar(
                    text(
                        "SELECT coalesce(sum(reserved),0) FROM daily_provider_requests"
                    )
                ),
            )
            print(
                "tenant first service spread seconds",
                c.scalar(
                    text(
                        "select max(a)-min(a) from (select min(accepted) a from accepted_steps group by tenant) q"
                    )
                ),
            )


if __name__ == "__main__":
    measure()
