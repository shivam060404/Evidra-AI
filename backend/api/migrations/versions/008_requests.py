"""Append-only request generations, testimony, interpretations and decisions."""

from alembic import op

from backend.api.app.core.db import (
    dependencies,
    interpretations,
    plans,
    requests,
    responses,
)

revision = "008"
down_revision = "007"


def upgrade():
    c = op.get_bind()
    for table in (requests, dependencies, responses, interpretations, plans):
        table.create(c)
        if c.dialect.name == "postgresql":
            name = table.name
            c.exec_driver_sql(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
            c.exec_driver_sql(
                f"CREATE POLICY isolation ON {name} USING (tenant=current_setting('app.tenant',true)) WITH CHECK (tenant=current_setting('app.tenant',true))"
            )
            c.exec_driver_sql(f"GRANT SELECT ON {name} TO appuser, workeruser")
            role = (
                "appuser"
                if table is responses
                else "appuser, workeruser"
                if table in (requests, dependencies)
                else "workeruser"
            )
            c.exec_driver_sql(f"GRANT INSERT ON {name} TO {role}")
