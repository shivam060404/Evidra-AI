"""Run in the Compose API and worker containers after the browser scenarios."""

import sys

from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from backend.api.app.core.db import (
    bind,
    cases,
    documents,
    engine,
    evidence_links,
    fact_versions,
    finding_revisions,
    meta,
    org,
    projections,
    snapshots,
)
from backend.api.app.core.settings import cfg
from backend.api.app.evidence.projection import compare


def denied(c, stmt, code):
    try:
        with c.begin_nested():
            c.execute(stmt)
    except DBAPIError as exc:
        assert exc.orig.sqlstate == code, exc.orig.sqlstate
        return
    raise AssertionError("Expected a rejected write")


def verify_shadow(c, role, tenants):
    count = 0
    for tenant in tenants:
        bind(c, tenant)
        rows = c.execute(select(snapshots)).mappings().all()
        for snap in rows:
            assert snap.tenant == tenant and compare(c, snap)
            count += 1
    assert count > 0
    for table in (projections, fact_versions, finding_revisions, evidence_links):
        assert not c.scalar(
            text("SELECT has_table_privilege(current_user,:name,'UPDATE,DELETE')"),
            {"name": table.name},
        )
        assert c.scalar(
            text("SELECT has_table_privilege(current_user,:name,'INSERT')"),
            {"name": table.name},
        ) == (role == "workeruser")
        for tenant in tenants:
            bind(c, tenant)
            sample = c.execute(select(table).limit(1)).mappings().first()
            if sample:
                break
        assert sample and sample.tenant == tenant
        bind(c, next(t for t in tenants if t != tenant))
        assert (
            c.scalar(
                select(table.c.snapshot).where(table.c.snapshot == sample.snapshot)
            )
            is None
        )
        denied(c, table.insert().values(**sample), "42501")
    if role == "workeruser":
        bind(c, sample.tenant)
        # Keep the tenant and case but cite a fact outside this snapshot.
        denied(
            c, evidence_links.insert().values(**dict(sample, fact="absent")), "23503"
        )
        # The concurrent command rehearsal supplies two cases in one tenant.
        for tenant in tenants:
            bind(c, tenant)
            pair = (
                c.execute(
                    select(fact_versions, documents.c.id.label("other_doc"))
                    .join(
                        documents,
                        (documents.c.tenant == fact_versions.c.tenant)
                        & (documents.c.cid != fact_versions.c.cid),
                    )
                    .limit(1)
                )
                .mappings()
                .first()
            )
            if pair:
                values = dict(pair)
                values.update(
                    document=values.pop("other_doc"), field="extra", fact="extra"
                )
                denied(c, fact_versions.insert().values(**values), "23503")
                break
        else:
            raise AssertionError("Run the command rehearsal before the shadow checks")
    print(f"Compared {count} snapshots with scoped shadow records")


def verify(role):
    if engine.dialect.name != "postgresql" or role not in {"appuser", "workeruser"}:
        raise RuntimeError(
            "Requires a migrated PostgreSQL demo and an application role"
        )
    with engine.begin() as c:
        assert c.scalar(text("SELECT current_user")) == role
        assert not c.scalar(
            text(
                "SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname=current_user"
            )
        )
        for table in meta.sorted_tables:
            if "tenant" in table.c:
                assert c.scalar(
                    text("SELECT row_security_active(CAST(:name AS regclass))"),
                    {"name": table.name},
                ), table.name
        assert not c.scalar(
            text(
                "SELECT has_table_privilege(current_user,'audit_events','UPDATE,DELETE')"
            )
        )
        assert c.scalar(
            text(
                "SELECT has_table_privilege(current_user,'sandbox_transactions','INSERT')"
            )
        ) == (role == "workeruser")
        assert c.scalar(
            text("SELECT has_table_privilege(current_user,'approvals','INSERT')")
        ) == (role == "appuser")
        assert c.scalar(select(cases.c.id)) is None
        for table in ("rule_releases", "release_manifests", "rule_decisions"):
            assert not c.scalar(
                text("SELECT has_table_privilege(current_user,:name,'UPDATE,DELETE')"),
                {"name": table},
            )
            assert c.scalar(
                text("SELECT has_table_privilege(current_user,:name,'INSERT')"),
                {"name": table},
            ) == (table == "rule_decisions" and role == "workeruser")
        for name in (
            "action_allocations",
            "allocation_settlements",
            "finding_dispositions",
            "evidence_requests",
            "request_dependencies",
            "evidence_responses",
            "evidence_interpretations",
            "investigation_plans",
        ):
            assert not c.scalar(
                text("SELECT has_table_privilege(current_user,:name,'UPDATE,DELETE')"),
                {"name": name},
            )
            expected = name in {"evidence_requests", "request_dependencies"} or (
                (name in {"evidence_responses", "finding_dispositions"})
                == (role == "appuser")
            )
            assert (
                c.scalar(
                    text("SELECT has_table_privilege(current_user,:name,'INSERT')"),
                    {"name": name},
                )
                == expected
            )
        for table in ("accepted_steps", "tenant_dispatch"):
            assert c.scalar(
                text("SELECT has_table_privilege(current_user,:name,'SELECT')"),
                {"name": table},
            ) == (role == "workeruser")
        assert not c.scalar(
            text(
                "SELECT has_table_privilege(current_user,'accepted_steps','UPDATE,DELETE')"
            )
        )
        assert c.scalar(
            text(
                "SELECT has_table_privilege(current_user,'request_deadlines','UPDATE')"
            )
        )
        assert not c.scalar(
            text(
                "SELECT has_table_privilege(current_user,'report_parts','UPDATE,DELETE')"
            )
        )
        assert c.scalar(
            text("SELECT has_table_privilege(current_user,'upload_stages','UPDATE')")
        ) == (role == "workeruser")
        assert c.scalar(
            text("SELECT has_table_privilege(current_user,'upload_stages','INSERT')")
        ) == (role == "appuser")
        tenants = list(c.scalars(select(org.c.id)))
        assert len(tenants) >= 2, "Run browser cases before this check"
        for tenant in tenants:
            bind(c, tenant)
            cid = c.scalar(select(cases.c.id))
            if cid:
                break
        else:
            raise AssertionError("Expected a seeded case")
        assert c.scalar(select(cases.c.tenant).where(cases.c.id == cid)) == tenant
        bind(c, next(t for t in tenants if t != tenant))
        assert c.scalar(select(cases.c.id).where(cases.c.id == cid)) is None
        assert (
            c.execute(
                cases.update().where(cases.c.id == cid).values(version=cases.c.version)
            ).rowcount
            == 0
        )
        denied(
            c,
            cases.update().where(cases.c.id == cid).values(engine_version="v2"),
            "42501",
        )
        if cfg.v2_shadow:
            verify_shadow(c, role, tenants)
        c.rollback()
    print(f"PostgreSQL role and tenant checks passed for {role}")


if __name__ == "__main__":
    verify(sys.argv[1])
