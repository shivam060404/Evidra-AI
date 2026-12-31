"""Only the pinned simulator release can run. No institutional execution path."""

from datetime import date

from sqlalchemy import select

from backend.packages.rules_engine import policy
from backend.packages.rules_engine.kfs import evaluate

from ..core.db import rule_decisions, rule_releases


def decision(c, d):
    scope = d.get("scope", {})
    when = d["docs"].get("sanction", {}).get("fields", {}).get("date", {}).get("value")
    abstain = {
        "status": "review required",
        "scope": scope,
        "date": when,
        "release_id": None,
        "rules": [{"status": "review required"}],
    }
    try:
        if date.fromisoformat(when).isoformat() != when:
            return abstain
    except (TypeError, ValueError):
        return abstain
    t = rule_releases.c
    release = (
        c.execute(
            select(rule_releases)
            .where(
                t.institution == scope.get("institution"),
                t.product == scope.get("product"),
                t.jurisdiction == scope.get("jurisdiction"),
                t.effective <= when,
            )
            .order_by(t.effective.desc())
            .limit(1)
        )
        .mappings()
        .first()
    )
    if (
        not release
        or (release.until and when >= release.until)
        or not policy.installed(release.policy_digest)
        or release.review_status != "independent review pending"
        or release.id != "demo-kfs-2026-10-01-v1"
        or d["result"]["review"] is None
    ):
        return abstain
    rules = evaluate(
        d["result"], when, release.institution, release.product, release.jurisdiction
    )
    if len(rules) != 3 or any(
        rule.get("version") != release.effective
        or rule.get("source_digest") != release.source_digest
        or rule.get("review_status") != release.review_status
        for rule in rules
    ):
        return abstain
    return {
        **abstain,
        "status": "sandbox review aid",
        "release_id": release.id,
        "policy_digest": release.policy_digest,
        "rules": rules,
    }


def current(c, row):
    d = row["data"]
    active = decision(c, d)
    if active["release_id"] is None or active["rules"] != d.get("rules"):
        return False
    t = rule_decisions.c
    return active == c.scalar(
        select(t.data).where(
            t.tenant == row["tenant"], t.cid == row["id"], t.snapshot == d["snapshot"]
        )
    )
