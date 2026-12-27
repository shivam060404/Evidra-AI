from alembic import op

from backend.api.app.core.db import provider_requests

revision = "003"
down_revision = "002"


def upgrade():
    conn = op.get_bind()
    provider_requests.create(conn)
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql(
            "GRANT SELECT, INSERT, UPDATE ON daily_provider_requests TO appuser, workeruser"
        )
