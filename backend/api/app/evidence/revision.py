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
        "checkpoint",
        "recommendation",
        "review_note",
        "asked",
        "next",
        "escalation",
        "clarification_counts",
        "question_id",
    ):
        data.pop(key, None)
    data["owner"] = "analyst"
    data["change"] = change
    row["status"] = "Investigating"
