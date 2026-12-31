import os
import re

import sqlalchemy as sa
from alembic import op

from backend.api.app.core.db import meta

revision = "001"
down_revision = None


def upgrade():
    c = op.get_bind()
    # The original bootstrap imports live metadata. Freeze the pre-006 cases
    # definition here so fresh installs and upgrades both reach the same 005.
    legacy = sa.MetaData()
    sa.Table(
        "cases",
        legacy,
        sa.Column("id", sa.String, primary_key=True),
        sa.Column(
            "tenant", sa.String, sa.ForeignKey("organizations.id"), nullable=False
        ),
        sa.Column("version", sa.Integer),
        sa.Column("status", sa.String),
        sa.Column("data", sa.JSON, nullable=False),
        sa.UniqueConstraint("tenant", "id"),
    )
    tables = [
        t
        for t in meta.sorted_tables
        if t.name
        not in {
            "report_parts",
            "upload_stages",
            "tenant_provider_requests",
            "accepted_steps",
            "tenant_dispatch",
            "request_deadlines",
            "evidence_requests",
            "request_dependencies",
            "evidence_responses",
            "evidence_interpretations",
            "investigation_plans",
            "action_allocations",
            "allocation_settlements",
            "finding_dispositions",
            "rule_releases",
            "release_manifests",
            "rule_decisions",
            "snapshot_projections",
            "fact_versions",
            "evidence_links",
            "finding_revisions",
            "pilot_sessions",
            "daily_pages",
            "daily_provider_requests",
            "http_windows",
            "demo_revocations",
        }
    ]
    for table in tables:
        if table.name != "cases":
            copy = table.to_metadata(legacy)
            for index in list(copy.indexes):
                if index.name in {
                    "ix_case_changes",
                    "ix_assignments",
                    "ix_jobs_due",
                    "ux_jobs_scope",
                    "ux_documents_scope",
                    "ux_snapshots_scope",
                }:
                    copy.indexes.remove(index)
    legacy.create_all(c)
    if c.dialect.name != "postgresql":
        return
    for role, var in [("appuser", "APP_PASSWORD"), ("workeruser", "WORKER_PASSWORD")]:
        password = os.environ[var]
        if not re.fullmatch("[a-zA-Z0-9]{12,100}", password):
            raise ValueError("Use random alphanumeric credentials")
        c.exec_driver_sql(f"CREATE ROLE {role} LOGIN PASSWORD '{password}'")
        c.exec_driver_sql(
            f"GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA public TO {role}"
        )
    for table in tables:
        name = table.name
        api = (
            "SELECT,INSERT"
            if name
            not in (
                "verifications",
                "sandbox_operations",
                "sandbox_transactions",
                "snapshots",
            )
            else "SELECT"
        )
        worker = (
            "SELECT,INSERT"
            if name
            in (
                "audit_events",
                "outbox_jobs",
                "reports",
                "snapshots",
                "sandbox_operations",
                "sandbox_transactions",
                "verifications",
            )
            else "SELECT"
        )
        if name == "cases":
            api += ",UPDATE"
        if name in ("cases", "outbox_jobs"):
            worker += ",UPDATE"
        c.exec_driver_sql(f"GRANT {api} ON {name} TO appuser")
        c.exec_driver_sql(f"GRANT {worker} ON {name} TO workeruser")
        if "tenant" in table.c:
            c.exec_driver_sql(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
            c.exec_driver_sql(
                f"CREATE POLICY isolation ON {name} USING (tenant=current_setting('app.tenant',true)) WITH CHECK (tenant=current_setting('app.tenant',true))"
            )
