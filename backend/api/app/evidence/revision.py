"""Invalidate the current analysis when a source changes."""

from fastapi import HTTPException


def ensure_editable(row):
    data = row["data"]
    if (
        data.get("busy")
        or data.get("failed_investigation")
        or row["status"] in ("Executing", "Reconciling")
        or any(x["status"] in ("unknown", "exception") for x in data["actions"])
    ):
        raise HTTPException(409, "Reconcile operation first")


def invalidate(row, change):
    data = row["data"]
    if data.get("result"):
        data["prior_findings"] = sorted(
            set(data.get("prior_findings", [])) | set(data["result"]["findings"])
        )
    for action in data["actions"]:
        if action["status"] in ("pending", "approved"):
            action["status"] = "invalidated"
    for key in (
        "snapshot",
        "result",
        "question",
        "explanation",
        "rules",
        "suggestion",
        "closure",
        "dispositions",
        "checkpoint",
        "recommendation",
        "review_note",
        "asked",
        "next",
        "escalation",
        "clarification_counts",
        "question_id",
        "generation",
        "affected",
        "plan",
        "internal_requests",
        "rule_release",
        "planner_mode",
    ):
        data.pop(key, None)
    data["owner"] = "analyst"
    data["change"] = change
    row["status"] = "Investigating"


def shadow_snapshot(c, row):
    """A shadow failure must not roll back a valid V1 investigation."""
    import time

    from sqlalchemy import select
    from sqlalchemy.exc import SQLAlchemyError

    from ..core.db import snapshots
    from ..core.telemetry import stage
    from .projection import project

    started = time.monotonic()
    try:
        with c.begin_nested():
            snap = (
                c.execute(
                    select(snapshots).filter_by(
                        tenant=row["tenant"], cid=row["id"], id=row["data"]["snapshot"]
                    )
                )
                .mappings()
                .one()
            )
            created = project(c, snap)
    except (SQLAlchemyError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
        stage("projection", started, outcome="failed", error=type(exc).__name__)
        if row["engine_version"] == "v2":
            raise
    else:
        stage("projection", started, outcome="created" if created else "matched")
