from decimal import Decimal

from backend.api.app.core.settings import cfg
from backend.packages.ai_gateway.sarvam.client import hypothesize
from backend.packages.shared.locators import locate

from ..evidence.tools import inspect_evidence


def suggest(r, docs=None):
    options_by_finding = {
        "fee": ("revised terms", "fee collection error"),
        "insurance": ("premium record comparison",),
        "rate": ("rate amendment omitted", "rate recorded incorrectly"),
        "months": ("tenure amendment omitted", "tenure recorded incorrectly"),
        "schedule": (
            "schedule version mismatch",
            "installment count recorded incorrectly",
        ),
        "residual": ("unitemized deduction", "net credit recorded incorrectly"),
    }
    eligible = {}
    facts = {}
    steps = ["review"]
    for link in r["links"]:
        issue = link["name"]
        if issue not in r["findings"]:
            continue
        refs = link.get("locators", [])
        if not refs or [ref["id"] for ref in refs] != link["facts"]:
            raise ValueError("Unresolved comparison")
        for ref in refs:
            kind, key = ref["document"], ref["field"]
            if locate(docs, kind, key) != ref:
                raise ValueError("Stale source")
            facts[ref["id"]] = {**ref, "value": docs[kind]["fields"][key]["value"]}
        for option in options_by_finding[issue]:
            eligible[option] = link["facts"]
        if issue == "insurance" and r.get("review") is not None:
            premium = docs["statement"]["fields"]["premium"]
            if Decimal(premium["value"]) > 0 and premium["origin"] == "extracted":
                eligible["authorization needs verification"] = [premium["id"]]
                steps.insert(0, "authorization")
    if r.get("review") is not None:
        for step, issues in [
            ("terms", {"rate", "months", "schedule"}),
            ("receipt", {"residual"}),
        ]:
            if issues.intersection(r["findings"]):
                steps.insert(-1, step)
    if not eligible:
        eligible["manual comparison" if r["findings"] else "matching charges"] = []
    options = list(eligible)
    ids = list(facts)
    context = {
        "options": options,
        "ids": ids,
        "steps": steps,
        "eligible": eligible,
        "facts": list(facts.values()),
    }
    raw, usage = (
        hypothesize(context)
        if cfg.mode == "live"
        else ({"hypotheses": options, "evidence": ids, "next": steps[0]}, {})
    )
    return dict(
        **inspect_evidence(raw, context, facts),
        usage=usage,
        model="sarvam-105b" if cfg.mode == "live" else "fixture-replay",
    )
