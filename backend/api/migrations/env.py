from alembic import context

from backend.api.app.core.db import engine

with engine.begin() as conn:
    context.configure(connection=conn)
    context.run_migrations()
