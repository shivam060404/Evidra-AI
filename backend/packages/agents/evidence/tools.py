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
    claims = {}
    cited = set(request.evidence)
    for option in request.hypotheses:
        permitted = context.get("eligible", {}).get(option)
        if permitted is None or (permitted and not cited.intersection(permitted)):
            raise ValueError("Unsupported evidence purpose")
        claims[option] = [key for key in permitted if key in cited]
    if cited != {key for keys in claims.values() for key in keys}:
        raise ValueError("Unrelated evidence")
    if request.next == "authorization":
        ids = claims.get("authorization needs verification", [])
        if not ids or any(facts[key]["purpose"] != "premium_deduction" for key in ids):
            raise ValueError("Missing evidence for insurance question")
    return dict(
        claims=claims,
        **request.model_dump(),
        tool="inspect",
        observations=[facts[key] for key in dict.fromkeys(request.evidence)],
    )
