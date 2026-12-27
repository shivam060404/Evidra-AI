import os
import re

from alembic import op

from backend.api.app.core.db import meta

revision = "001"
down_revision = None


def upgrade():
    c = op.get_bind()
    tables = [
        t
        for t in meta.sorted_tables
        if t.name
        not in {
            "pilot_sessions",
            "daily_pages",
            "daily_provider_requests",
            "http_windows",
            "demo_revocations",
        }
    ]
    meta.create_all(c, tables=tables)
    if c.dialect.name != "postgresql":
        return
    for role, var in [("appuser", "APP_PASSWORD"), ("workeruser", "WORKER_PASSWORD")]:
        password = os.environ[var]
        if not re.fullmatch("[a-zA-Z0-9]{12,100}", password):
            raise ValueError("Use random alphanumeric credentials")
        c.exec_driver_sql(f"CREATE ROLE {role} LOGIN PASSWORD '{password}'")
        c.exec_driver_sql(
            f"GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA public TO {role}"
        )
    for table in tables:
        name = table.name
        api = (
            "SELECT,INSERT"
            if name
            not in (
                "verifications",
                "sandbox_operations",
                "sandbox_transactions",
                "snapshots",
            )
            else "SELECT"
        )
        worker = (
            "SELECT,INSERT"
            if name
            in (
                "audit_events",
                "outbox_jobs",
                "reports",
                "snapshots",
                "sandbox_operations",
                "sandbox_transactions",
                "verifications",
            )
            else "SELECT"
        )
        if name == "cases":
            api += ",UPDATE"
        if name in ("cases", "outbox_jobs"):
            worker += ",UPDATE"
        c.exec_driver_sql(f"GRANT {api} ON {name} TO appuser")
        c.exec_driver_sql(f"GRANT {worker} ON {name} TO workeruser")
        if "tenant" in table.c:
            c.exec_driver_sql(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
            c.exec_driver_sql(
                f"CREATE POLICY isolation ON {name} USING (tenant=current_setting('app.tenant',true)) WITH CHECK (tenant=current_setting('app.tenant',true))"
            )
