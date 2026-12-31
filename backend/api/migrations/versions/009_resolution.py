"""Immutable finding decisions, reserved amounts and terminal settlements."""

from alembic import op

from backend.api.app.core.db import allocations, dispositions, settlements

revision = "009"
down_revision = "008"


def upgrade():
    c = op.get_bind()
    for table in (allocations, settlements, dispositions):
        table.create(c)
        if c.dialect.name == "postgresql":
            name = table.name
            role = "appuser" if table is dispositions else "workeruser"
            c.exec_driver_sql(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
            c.exec_driver_sql(
                f"CREATE POLICY isolation ON {name} USING (tenant=current_setting('app.tenant',true)) WITH CHECK (tenant=current_setting('app.tenant',true))"
            )
            c.exec_driver_sql(f"GRANT SELECT ON {name} TO appuser,workeruser")
            c.exec_driver_sql(f"GRANT INSERT ON {name} TO {role}")
