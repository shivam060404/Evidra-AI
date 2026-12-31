"""Scoped report parts, staged uploads, provider attempt budgets and deltas."""

from alembic import op

from backend.api.app.core.db import (
    assignment_index,
    changes_index,
    report_parts,
    stages,
    tenant_requests,
)

revision = "011"
down_revision = "010"


def upgrade():
    c = op.get_bind()
    changes_index.create(c)
    assignment_index.create(c)
    for table in (report_parts, stages, tenant_requests):
        table.create(c)
        if c.dialect.name != "postgresql":
            continue
        name = table.name
        c.exec_driver_sql(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
        c.exec_driver_sql(
            f"CREATE POLICY isolation ON {name} USING (tenant=current_setting('app.tenant',true)) WITH CHECK (tenant=current_setting('app.tenant',true))"
        )
        if table is stages:
            c.exec_driver_sql("GRANT SELECT,INSERT,DELETE ON upload_stages TO appuser")
            c.exec_driver_sql(
                "GRANT SELECT,UPDATE,DELETE ON upload_stages TO workeruser"
            )
        else:
            grants = (
                "SELECT,INSERT" if table is report_parts else "SELECT,INSERT,UPDATE"
            )
            c.exec_driver_sql(f"GRANT {grants} ON {name} TO appuser,workeruser")
