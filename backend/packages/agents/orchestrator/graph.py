from decimal import Decimal
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from backend.packages.financial_engine.reconcile import reconcile
from backend.packages.rules_engine.kfs import evaluate
from backend.packages.rules_engine.policy import authorize

from ..investigation.clarifications import TERMS, current_replies, open_question
from ..investigation.hypotheses import suggest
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


def investigate(row, resume=False):
    d = row["data"]
    config = {"configurable": {"checkpoint_ns": "", "thread_id": d["run"]}}
    memory = restore(config, d.get("checkpoint") if resume else None)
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
        d["suggestion"] = suggest(d["result"], d["docs"])
        return {"options": d["suggestion"]["hypotheses"], "calls": s["calls"] + 1}

    def rules(s):
        d["rules"] = evaluate(
            d["result"],
            d["docs"]["sanction"].get("fields", {}).get("date", {}).get("value"),
        )
        return {"calls": s["calls"] + 1}

    def clarify(s):
        r = d["result"]
        ask = (
            "insurance" in s["findings"]
            # The six supported documents contain no signed authorization.
            # A conflicting policy alone cannot establish a deduction.
            and Decimal(r["premium"]) > 0
            and not d.get("asked")
            and s["iteration"] <= 8
            and s["calls"] < 25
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
            open_question(d, "authorization", explanation)
        return {
            "question": "authorization" if ask else "",
            "next": "authorization" if ask else "review",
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
                or reconcile(d["docs"], d["loan"]) != d["result"]
            ):
                raise ValueError("Stale evidence or missing confirmed reply")
            issues = sorted(set(s["findings"]) & {"rate", "months", "schedule"})
            if (
                s["question"] == "authorization"
                and issues
                and s["iteration"] < 8
                and s["calls"] < 25
                and not d.get("clarification_counts", {}).get("terms")
            ):
                open_question(d, "terms", TERMS)
                return {
                    "next": "terms",
                    "question": "terms",
                    "event": row["version"],
                    "iteration": s["iteration"] + 1,
                }
            d["review_note"] = (
                "Borrower evidence is reported. Verify remaining findings against source records."
            )
        d.pop("question", None)
        d.pop("question_id", None)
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
    d["checkpoint"] = persist(memory, config)
    d["next"] = state["next"]
    row["status"] = "AwaitingEvidence" if state["question"] else "Review"
    d["owner"] = "borrower" if state["question"] else "analyst"
