from alembic import op

from backend.api.app.core.db import http_windows

revision = "004"
down_revision = "003"


def upgrade():
    conn = op.get_bind()
    http_windows.create(conn)
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql("GRANT SELECT, INSERT, UPDATE ON http_windows TO appuser")
