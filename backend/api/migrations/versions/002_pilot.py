from alembic import op

from backend.api.app.core.db import budgets, sessions

revision = "002"
down_revision = "001"


def upgrade():
    conn = op.get_bind()
    sessions.create(conn)
    budgets.create(conn)
    op.create_index("ix_jobs_ready", "outbox_jobs", ["tenant", "status", "until"])
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql(
            "GRANT SELECT, INSERT, UPDATE ON pilot_sessions, daily_pages TO appuser"
        )
