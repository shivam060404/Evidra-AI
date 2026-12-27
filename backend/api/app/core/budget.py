from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .db import budgets, engine, provider_requests
from .settings import cfg


def reserve(c, pages):
    """Atomic global cap on admitted pages. Retries retain the admission."""
    if cfg.mode != "live":
        return
    day = datetime.now(timezone.utc).date().isoformat()
    limit = cfg.live_pages_per_day
    insert = pg_insert if c.dialect.name == "postgresql" else sqlite_insert
    statement = (
        insert(budgets)
        .values(day=day, reserved=pages)
        .on_conflict_do_update(
            index_elements=[budgets.c.day],
            set_={"reserved": budgets.c.reserved + pages},
            where=budgets.c.reserved + pages <= limit,
        )
        .returning(budgets.c.reserved)
    )
    if pages > limit or c.scalar(statement) is None:
        raise HTTPException(
            429, "Daily live extraction limit reached. Resets at 00:00 UTC."
        )


class ProviderBudgetExhausted(RuntimeError):
    pass


def reserve_provider_request():
    """Commit one admission before network I/O, including failed attempts."""
    limit = cfg.live_requests_per_day
    if limit is None:
        return
    day = datetime.now(timezone.utc).date().isoformat()
    with engine.begin() as c:
        insert = pg_insert if c.dialect.name == "postgresql" else sqlite_insert
        counter = provider_requests
        statement = (
            insert(counter)
            .values(day=day, reserved=1)
            .on_conflict_do_update(
                index_elements=[counter.c.day],
                set_={"reserved": counter.c.reserved + 1},
                where=counter.c.reserved < limit,
            )
            .returning(counter.c.reserved)
        )
        if not limit or c.scalar(statement) is None:
            raise ProviderBudgetExhausted("Daily Sarvam request limit reached")
