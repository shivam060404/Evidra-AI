"""Operator-only redacted status of durable work and observed provider usage."""

from collections import Counter
from datetime import datetime, timezone
from time import time

from sqlalchemy import func

from backend.api.app.core.db import bind, engine, jobs, org, provider_requests, select
from backend.api.app.core.settings import cfg


def status():
    UTC_day = datetime.now(timezone.utc).date().isoformat()
    counts = Counter()
    expired_leases = 0
    started = time()
    with engine.begin() as c:
        for tenant in list(c.scalars(select(org.c.id))):
            bind(c, tenant)
            for state, count in c.execute(
                select(jobs.c.status, func.count())
                .where(jobs.c.tenant == tenant)
                .group_by(jobs.c.status)
            ):
                counts[state] += count
            expired_leases += c.scalar(
                select(func.count())
                .select_from(jobs)
                .where(
                    jobs.c.tenant == tenant,
                    jobs.c.status == "leased",
                    jobs.c.until < started,
                )
            )
        used = c.scalar(
            select(provider_requests.c.reserved).where(
                provider_requests.c.day == UTC_day
            )
        )
    return {
        "mode": cfg.mode,
        "jobs": dict(counts),
        "expired_leases": expired_leases,
        "provider_attempts_today_utc": used or 0,
        "provider_attempts_limit": cfg.live_requests_per_day,
    }


if __name__ == "__main__":
    import json

    print(json.dumps(status(), sort_keys=True))
