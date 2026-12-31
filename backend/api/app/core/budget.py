from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .db import bind, budgets, engine, provider_requests, tenant_requests
from .settings import cfg


def reserve(c, pages):
    """Atomic global cap on admitted pages. Retries retain the admission."""
    if cfg.mode != "live":
        return
    day = datetime.now(UTC).date().isoformat()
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


active_tenant = ContextVar("active_tenant", default=None)


@contextmanager
def provider_scope(tenant):
    token = active_tenant.set(tenant)
    try:
        yield
    finally:
        active_tenant.reset(token)


def reserve_provider_request():
    """Commit one admission before network I/O, including failed attempts."""
    limit = cfg.live_requests_per_day
    tenant = active_tenant.get()
    if limit is None and not tenant:
        return
    day = datetime.now(UTC).date().isoformat()
    with engine.begin() as c:
        insert = pg_insert if c.dialect.name == "postgresql" else sqlite_insert
        if tenant:
            bind(c, tenant)
            counter = tenant_requests
            cap = cfg.tenant_requests_per_day
            grant = (
                insert(counter)
                .values(day=day, tenant=tenant, reserved=1)
                .on_conflict_do_update(
                    index_elements=[counter.c.tenant, counter.c.day],
                    set_={"reserved": counter.c.reserved + 1},
                    where=counter.c.reserved < cap,
                )
                .returning(counter.c.reserved)
            )
            if not cap or c.scalar(grant) is None:
                raise ProviderBudgetExhausted("Daily tenant request limit reached")
        if limit is None:
            return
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
