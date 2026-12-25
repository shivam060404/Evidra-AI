"""Read-only agent tools. Callers supply the snapshot, never a database connection."""

from pydantic import BaseModel, ConfigDict


class Inspection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hypotheses: list[str]
    evidence: list[str]
    next: str


def inspect_evidence(raw, context, facts):
    request = Inspection.model_validate(raw)
    allowed = set(context["ids"])
    if (
        not request.hypotheses
        or set(request.hypotheses) - set(context["options"])
        or set(request.evidence) - allowed
        or request.next not in context["steps"]
        or (allowed and not request.evidence)
        or len(request.evidence) > 25
    ):
        raise ValueError("Unsupported model reference")
    return dict(
        **request.model_dump(),
        tool="inspect",
        observations=[facts[key] for key in dict.fromkeys(request.evidence)],
    )
