"""Server-selected case ownership. Closing admissions never changes existing owners."""

from sqlalchemy import func

from .settings import cfg


def new_owner(tenant):
    return "v2" if cfg.v2_admissions and tenant and tenant == cfg.v2_workspace else "v1"


def supported(row):
    return row["engine_version"] == "v1" or (
        row["engine_version"] == "v2"
        and bool(cfg.v2_workspace)
        and row["tenant"] == cfg.v2_workspace
    )


def eligible(cases):
    legacy = cases.c.engine_version == "v1"
    if not cfg.v2_workspace:
        return legacy
    return legacy | (
        (cases.c.engine_version == "v2") & (cases.c.tenant == cfg.v2_workspace)
    )


def job_owner(jobs):
    # Jobs created before engine routing all belong to v1.
    return func.coalesce(jobs.c.data["engine_version"].as_string(), "v1")
