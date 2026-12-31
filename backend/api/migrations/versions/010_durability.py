"""Deadline and claim recovery for existing v1 investigations."""

from alembic import op
from sqlalchemy import select

from backend.api.app.core.db import (
    cases,
    deadlines,
    dispatch,
    job_scope,
    jobs_due,
    requests,
    steps,
)
from backend.api.app.core.durable import start

revision = "010"
down_revision = "009"


def upgrade():
    c = op.get_bind()
    jobs_due.create(c)
    job_scope.create(c)
    for table in (deadlines, dispatch, steps):
        table.create(c)
        if c.dialect.name == "postgresql":
            name = table.name
            c.exec_driver_sql(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
            c.exec_driver_sql(
                f"CREATE POLICY isolation ON {name} USING (tenant=current_setting('app.tenant',true)) WITH CHECK (tenant=current_setting('app.tenant',true))"
            )
            grants = "SELECT,INSERT" if table is steps else "SELECT,INSERT,UPDATE"
            roles = "workeruser,appuser" if table is deadlines else "workeruser"
            c.exec_driver_sql(f"GRANT {grants} ON {name} TO {roles}")
    for row in c.execute(
        select(cases).where(cases.c.engine_version == "v1", cases.c.status != "Closed")
    ).mappings():
        d = row.data
        answered = {m.get("question_id") for m in d.get("messages", [])}
        for req in [d, *d.get("internal_requests", [])]:
            if not req.get("generation") or req.get("question_id") in answered:
                continue
            key = {
                "tenant": row.tenant,
                "cid": row.id,
                "request_id": req["question_id"],
                "generation": req["generation"],
            }
            if c.scalar(select(requests.c.request_id).filter_by(**key)):
                start(c, key, req["question"], "borrower" if req is d else "analyst")
