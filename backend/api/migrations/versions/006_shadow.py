"""Add engine ownership and tenant-scoped append-only projections."""

from alembic import op

from backend.api.app.core.db import (
    cases,
    document_scope,
    evidence_links,
    fact_versions,
    finding_revisions,
    projections,
    snapshot_scope,
)

revision = "006"
down_revision = "005"
tables = (projections, fact_versions, finding_revisions, evidence_links)


def upgrade():
    conn = op.get_bind()
    op.add_column("cases", cases.c.engine_version)
    for index in (document_scope, snapshot_scope):
        index.create(conn)
    for table in tables:
        table.create(conn)
        if conn.dialect.name == "postgresql":
            name = table.name
            conn.exec_driver_sql(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
            conn.exec_driver_sql(
                f"CREATE POLICY isolation ON {name} USING (tenant=current_setting('app.tenant',true)) WITH CHECK (tenant=current_setting('app.tenant',true))"
            )
            conn.exec_driver_sql(f"GRANT SELECT ON {name} TO appuser, workeruser")
            conn.exec_driver_sql(f"GRANT INSERT ON {name} TO workeruser")
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql("REVOKE UPDATE ON cases FROM appuser, workeruser")
        conn.exec_driver_sql(
            # V1 rollback images update every original column, including unchanged keys.
            "GRANT UPDATE (id, tenant, version, status, data) ON cases TO appuser, workeruser"
        )
