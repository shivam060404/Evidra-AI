from backend.api.app.core.settings import cfg
from backend.packages.ai_gateway.sarvam.client import hypothesize

from ..evidence.tools import inspect_evidence


def suggest(r, docs=None):
    options_by_finding = {
        "fee": ("revised terms", "fee collection error"),
        "insurance": ("separate authorization", "missing disclosure"),
        "rate": ("rate amendment omitted", "rate recorded incorrectly"),
        "months": ("tenure amendment omitted", "tenure recorded incorrectly"),
        "schedule": (
            "schedule version mismatch",
            "installment count recorded incorrectly",
        ),
        "residual": ("unitemized deduction", "net credit recorded incorrectly"),
    }
    options = [
        option
        for finding in r["findings"]
        for option in options_by_finding.get(finding, ())
    ]
    ids = list(
        dict.fromkeys(
            fact
            for link in r["links"]
            if link["relation"] == "contradicts"
            for fact in link["facts"]
        )
    )
    if not options:
        options = ["manual comparison"] if r["findings"] else ["matching charges"]
    steps = ["authorization", "review"] if "insurance" in r["findings"] else ["review"]
    context = dict(options=options, ids=ids, steps=steps, comparisons=r["links"])
    facts = {
        f["id"]: dict(
            id=f["id"], document=kind, field=k, value=f["value"], page=f["page"]
        )
        for kind, doc in (docs or {}).items()
        for k, f in doc.get("fields", {}).items()
    }
    context["facts"] = [facts[key] for key in ids]
    raw, usage = (
        hypothesize(context)
        if cfg.mode == "live"
        else (dict(hypotheses=options, evidence=ids, next=steps[0]), {})
    )
    return dict(
        **inspect_evidence(raw, context, facts),
        usage=usage,
        model="sarvam-105b" if cfg.mode == "live" else "fixture-replay",
    )
