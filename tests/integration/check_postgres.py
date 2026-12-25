"""Run in the Compose API and worker containers after the browser scenarios."""

import sys

from sqlalchemy import select, text

from backend.api.app.core.db import bind, cases, engine, meta, org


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
        c.rollback()
    print(f"PostgreSQL role and tenant checks passed for {role}")


if __name__ == "__main__":
    verify(sys.argv[1])
