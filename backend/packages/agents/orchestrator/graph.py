from decimal import Decimal
from typing import TypedDict

import httpx
from langgraph.graph import END, START, StateGraph

from backend.api.app.core.budget import ProviderBudgetExhausted
from backend.api.app.core.settings import cfg
from backend.packages.financial_engine.reconcile import previous, reconcile
from backend.packages.rules_engine.policy import authorize

from ..investigation.clarifications import current_replies, next_followup, open_question
from ..investigation.hypotheses import suggest
from ..investigation.planner import route
from .checkpoints import persist, restore


class State(TypedDict, total=False):
    tenant: str
    case: str
    run: str
    snapshot: str
    findings: list[str]
    options: list[str]
    question: str
    next: str
    calls: int
    iteration: int
    event: int


def investigate(row, resume, evaluate):
    d = row["data"]
    config = {"configurable": {"checkpoint_ns": "", "thread_id": d["run"]}}
    scope = {
        "tenant": row["tenant"],
        "case": row["id"],
        "run": d["run"],
        "snapshot": d["snapshot"],
    }
    memory = restore(config, d.get("checkpoint") if resume else None, scope)
    if authorize("inspect", "worker", row["status"]) != "ALLOW":
        raise ValueError()

    def load(s):
        if s["snapshot"] != d["snapshot"]:
            raise ValueError("Stale checkpoint")
        return {"event": row["version"], "calls": s["calls"] + 1}

    def calculate(s):
        d["result"] = reconcile(d["docs"], d["loan"])
        return {"findings": d["result"]["findings"], "calls": s["calls"] + 1}

    def hypotheses(s):
        d["planner_mode"] = cfg.planner_mode
        try:
            d["suggestion"] = suggest(d["result"], d["docs"])
        except ProviderBudgetExhausted:
            raise
        except Exception as exc:
            if isinstance(exc, httpx.TransportError):
                raise TimeoutError("Unconfirmed model outcome") from exc
            if (
                isinstance(exc, httpx.HTTPStatusError)
                and exc.response.status_code == 402
            ):
                raise
            d["suggestion"] = {
                "hypotheses": [],
                "evidence": [],
                "next": "review",
                "model": "deterministic-fallback",
                "usage": {},
            }
        return {"options": d["suggestion"]["hypotheses"], "calls": s["calls"] + 1}

    def rules(s):
        d["rules"] = evaluate(d)["rules"]
        return {"calls": s["calls"] + 1}

    def clarify(s):
        r = d["result"]
        ask = (
            "insurance" in s["findings"]
            # The six supported documents contain no signed authorization.
            # A conflicting policy alone cannot establish a deduction.
            and r["review"] is not None
            and Decimal(r["premium"]) > 0
            and d["docs"]["statement"]["fields"]["premium"]["origin"] == "extracted"
            and not d.get("asked")
            and s["iteration"] <= cfg.planning_iterations
            and s["calls"] < cfg.planning_calls
        )
        if ask:
            explanation = {
                "hi-IN": f"स्टेटमेंट में ₹{r['fee']} प्रोसेसिंग फीस और ₹{r['premium']} बीमा के लिए कटे हैं। बीमा की सहमति का रिकॉर्ड अभी नहीं मिला है। क्या आपके पास बीमा की रसीद या सहमति पत्र है?",
                "en-IN": f"The statement shows INR {r['fee']} processing fee and INR {r['premium']} insurance. We have no separate record of consent. Do you have a receipt or insurance authorization?",
            }
            if any(
                d["docs"]["statement"]["fields"][k]["origin"] != "extracted"
                for k in ("fee", "premium")
            ):
                explanation = {
                    "hi-IN": "बीमा की रकम की जाँच जारी है। क्या आपके पास बीमा की रसीद या सहमति पत्र है?",
                    "en-IN": "We are checking the insurance amount. Do you have a receipt or insurance authorization?",
                }
        question = route(d, None, ("authorization", explanation) if ask else None)
        if question:
            open_question(d, *question)
        issue = question[0] if question else ""
        return {
            "question": issue,
            "next": issue or "review",
        }

    def resolve(s):
        if (
            s["snapshot"] != d["snapshot"]
            or s["run"] != d["run"]
            or s["case"] != row["id"]
            or s["tenant"] != row["tenant"]
        ):
            raise ValueError()
        if s["question"]:
            if (
                s["question"] != d.get("question")
                or len(current_replies(d)) != 1
                or current_replies(d)[0].get("confirmed") is not True
                or s["event"] >= row["version"]
                or (reconcile if "checks" in d["result"] else previous)(
                    d["docs"], d["loan"], legacy="authorization" not in d["result"]
                )
                != d["result"]
            ):
                raise ValueError("Stale evidence or missing confirmed reply")
            followup = next_followup(d, s["findings"], s["question"])
            followup = route(d, current_replies(d)[0], followup)
            if (
                followup
                and s["iteration"] < cfg.planning_iterations
                and s["calls"] < cfg.planning_calls
            ):
                issue = followup[0]
                open_question(d, *followup)
                return {
                    "next": issue,
                    "question": issue,
                    "event": row["version"],
                    "iteration": s["iteration"] + 1,
                    "calls": s["calls"] + 1,
                }
            d["review_note"] = (
                "Borrower evidence is reported. Verify remaining findings against source records."
            )
        d.pop("question", None)
        d.pop("question_id", None)
        d.pop("generation", None)
        d.pop("affected", None)
        if s["findings"]:
            d["escalation"] = {
                "findings": s["findings"],
                "reason": "Unresolved findings require staff review of source evidence",
            }
        d["recommendation"] = "review_task" if s["findings"] else "no_action"
        return {"next": "review", "event": row["version"], "question": ""}

    g = StateGraph(State)
    for name, node in [
        ("load", load),
        ("reconcile", calculate),
        ("hypotheses", hypotheses),
        ("evaluate", rules),
        ("clarify", clarify),
        ("resolve", resolve),
    ]:
        g.add_node(name, node)
    for a, b in zip(
        [START, "load", "reconcile", "hypotheses", "evaluate", "clarify", "resolve"],
        ["load", "reconcile", "hypotheses", "evaluate", "clarify", "resolve"],
    ):
        g.add_edge(a, b)
    g.add_conditional_edges(
        "resolve",
        lambda state: "resolve" if state["question"] else END,
        {"resolve": "resolve", END: END},
    )
    graph = g.compile(checkpointer=memory, interrupt_before=["resolve"])
    initial = State(
        tenant=row["tenant"],
        case=row["id"],
        run=d["run"],
        snapshot=d["snapshot"],
        calls=0,
        iteration=1,
    )
    state = graph.invoke(None if resume else initial, config)
    if not resume and not state["question"]:
        state = graph.invoke(None, config)
    d["checkpoint"] = persist(memory, config, scope, state["next"], d.get("busy"))
    d["next"] = state["next"]
    row["status"] = "AwaitingEvidence" if state["question"] else "Review"
    d["owner"] = "borrower" if state["question"] else "analyst"
