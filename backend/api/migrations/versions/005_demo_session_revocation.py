from alembic import op

from backend.api.app.core.db import demo_revocations

revision = "005"
down_revision = "004"


def upgrade():
    conn = op.get_bind()
    demo_revocations.create(conn)
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql("GRANT SELECT, INSERT ON demo_revocations TO appuser")
