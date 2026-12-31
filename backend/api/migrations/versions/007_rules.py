"""Append-only sandbox release registry and historical decisions."""

from alembic import op

from backend.api.app.core.db import release_manifests, rule_decisions, rule_releases

revision = "007"
down_revision = "006"

seed = {
    "id": "demo-kfs-2026-10-01-v1",
    "institution": "commercial bank",
    "product": "MSME term loan",
    "jurisdiction": "IN",
    "effective": "2026-10-01",
    "source_digest": "47a87c94194e9cb31a04783a95936dc4a30f5d88c6bc923f893f2904b5093c4a",
    "review_status": "independent review pending",
    "policy_digest": "1441f1b124bfbbc2bef030abd8b6adce46e6bb9427f371d862b822d769e3b2ca",
}


def upgrade():
    c = op.get_bind()
    for table in (rule_releases, release_manifests, rule_decisions):
        table.create(c)
    c.execute(rule_releases.insert().values(**seed))
    if c.dialect.name == "postgresql":
        c.exec_driver_sql(
            "GRANT SELECT ON rule_releases,release_manifests,rule_decisions TO appuser,workeruser"
        )
        c.exec_driver_sql("GRANT INSERT ON rule_decisions TO workeruser")
        c.exec_driver_sql("ALTER TABLE rule_decisions ENABLE ROW LEVEL SECURITY")
        c.exec_driver_sql(
            "CREATE POLICY isolation ON rule_decisions USING (tenant=current_setting('app.tenant',true)) WITH CHECK (tenant=current_setting('app.tenant',true))"
        )
