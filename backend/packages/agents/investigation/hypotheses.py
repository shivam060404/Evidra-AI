from backend.api.app.core.settings import cfg
from backend.packages.ai_gateway.sarvam.client import hypothesize

from ..evidence.tools import inspect_evidence


def suggest(r, docs=None):
    options = []
    ids = []
    for link in r["links"]:
        if link["relation"] == "contradicts":
            ids.extend(link["facts"])
    if "fee" in r["findings"]:
        options += ["revised terms", "fee collection error"]
    if "insurance" in r["findings"]:
        options += ["separate authorization", "missing disclosure"]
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
