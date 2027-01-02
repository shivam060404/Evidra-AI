"""Bounded evidence planning. No ledger, provider, or messaging capability."""

import re
from decimal import Decimal
from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from backend.packages.shared.locators import locate

from .clarifications import RECEIPT, TERMS, allocate

PROMPTS = {
    "terms": TERMS,
    "receipt": RECEIPT,
    "authorization_record": {
        "en-IN": "Can you provide the approved synthetic signed insurance authorization for this loan? You can also describe it.",
        "hi-IN": "क्या आप इस ऋण के बीमा का स्वीकृत नमूना सहमति पत्र दे सकते हैं या उसका विवरण बता सकते हैं?",
    },
    "lender": {
        "en-IN": "Obtain the lender’s original insurance authorization and reconcile the borrower’s statement.",
        "hi-IN": "ऋणदाता से बीमा का मूल सहमति रिकॉर्ड लेकर उधारकर्ता के बयान की जाँच करें।",
    },
    "fee_record": {
        "en-IN": "Verify the collection record against the quoted and contracted fees.",
        "hi-IN": "वसूल किए गए शुल्क का प्रस्ताव और अनुबंध से मिलान करें।",
    },
    "policy_record": {
        "en-IN": "Compare the original policy receipt with the statement premium.",
        "hi-IN": "मूल पॉलिसी रसीद और स्टेटमेंट के प्रीमियम का मिलान करें।",
    },
    "review": {
        "en-IN": "Staff review of unresolved source evidence.",
        "hi-IN": "शेष साक्ष्य की कर्मचारी द्वारा समीक्षा।",
    },
}


def prompt(step, r):
    if step in ("authorization", "explain"):
        amount = r["premium"]
        if step == "explain":
            return {
                "en-IN": f"The INR {amount} is the insurance premium in your disbursement statement, separate from the processing fee. Did you agree to this insurance?",
                "hi-IN": f"स्टेटमेंट में ₹{amount} बीमा प्रीमियम है, प्रोसेसिंग शुल्क अलग है। क्या आपने इस बीमा की सहमति दी थी?",
            }
        return {
            "en-IN": f"The statement shows INR {amount} for insurance. Did you authorize this deduction, or do you have a signed record?",
            "hi-IN": f"स्टेटमेंट में बीमा के लिए ₹{amount} की कटौती है। क्या आपने इसकी अनुमति दी थी या आपके पास हस्ताक्षरित सहमति पत्र है?",
        }
    return PROMPTS[step]


def interpret(message, result):
    if not message:
        return {}
    text = message["text"].casefold().replace("’", "'")
    intent = "reported"
    if message["question"] in (
        "authorization",
        "authorization_record",
        "explain",
        "reviewer",
    ):
        denial = re.search(
            r"\b(?:did not|didn't|never|do not|don't) (?:give (?:my )?)?(?:agree|consent|authori[sz]e)|without my consent|(?:सहमति|अनुमति) नहीं दी|सहमत नहीं",
            text,
        )
        offer = re.search(
            r"\b(?:i have|i can (?:send|provide|share))\b.{0,40}\b(?:signed|authorization|authorisation|consent form)\b|मेरे पास.{0,32}(?:सहमति पत्र|हस्ताक्षरित)",
            text,
        )
        unsure = re.search(
            r"not sure|which charge|unclear|पता नहीं|कौन सी|समझ नहीं", text
        )
        if re.search(r"\b(?:no|not|never|without|haven't|can't|cannot)\b|नहीं", text):
            offer = None
        if denial and offer:
            intent = "conflict"
        elif unsure:
            intent = "uncertain"
        elif denial:
            intent = "denial"
        elif offer:
            intent = "offer"
        elif re.search(r"\bi (?:agreed|consented|authorized)\b|मैंने सहमति दी", text):
            intent = "affirmation"
    # Consume complete numeric tokens. Let the money parser reject invalid precision.
    values = re.findall(r"(?<![\d,./-])\d+(?:[.,]\d+)*(?![\d/-])", text)
    amount = None
    if (
        len(values) == 1
        and re.search("received|credited|मिले|जमा", text)
        and not re.search("did not receive|never received|नहीं मिले", text)
    ):
        from backend.packages.ai_gateway.schemas.documents import normalize

        try:
            amount = normalize("credit", values[0])
        except ValueError:
            pass
    return {
        "intent": intent,
        "reported_credit": amount,
        "different_credit": bool(
            amount
            and result.get("credit")
            and Decimal(amount) != Decimal(result["credit"])
        ),
        "attachment": bool(message.get("attachment_id")),
        "origin": "reported",
        "request": message.get("question_id"),
        "generation": message.get("generation"),
    }


class State(TypedDict, total=False):
    meaning: dict
    affected: list
    candidates: list
    selected: str
    override: str
    validation: str
    decision: dict


def plan(d, reply, baseline):
    r = d["result"]
    findings = r["findings"]
    counts = d.get("clarification_counts", {})
    model = d["suggestion"]
    links = {
        link["name"]: link["locators"]
        for link in r["links"]
        if link["name"] in findings
    }

    def read(s):
        meaning = interpret(reply, r)
        if meaning:
            earlier = {
                interpret(m, r)["intent"]
                for m in d["messages"]
                if m["run"] == d["run"]
                and m.get("question_id") != reply.get("question_id")
            }
            if {meaning["intent"], *earlier} >= {"affirmation", "denial"}:
                meaning["intent"] = "conflict"
        return {"meaning": meaning}

    def affected(s):
        names = list(d.get("affected", findings)) if reply else list(findings)
        if s["meaning"].get("different_credit") and "residual" not in names:
            names.append("reported_credit")
        return {"affected": names}

    def generate(s):
        candidates = []

        def add(step, names, refs, owner="borrower"):
            if (
                not refs
                or counts.get(step)
                or any(x["question"] == step for x in d.get("internal_requests", []))
            ):
                return
            if owner == "borrower" and any(
                ref["origin"] != "extracted" for ref in refs
            ):
                return
            if owner == "borrower" and reply and reply["question"] == "reviewer":
                return
            if owner == "borrower" and d.get("asked", 0) >= 3:
                return
            candidates.append(
                {"id": step, "owner": owner, "findings": names, "refs": refs}
            )

        meaning = s["meaning"]
        intent = meaning.get("intent")
        if r["review"] is not None:
            premium = [
                ref
                for ref in links.get("insurance", [])
                if ref["purpose"] == "premium_deduction"
                and ref["origin"] == "extracted"
            ]
            if premium and r.get("positive_premium"):
                if intent in ("denial", "conflict") or (
                    intent == "affirmation"
                    and (
                        meaning.get("attachment") or counts.get("authorization_record")
                    )
                ):
                    add("lender", ["insurance"], premium, "analyst")
                elif intent in ("offer", "affirmation") and not meaning["attachment"]:
                    add("authorization_record", ["insurance"], premium)
                elif intent == "uncertain":
                    add("explain", ["insurance"], premium)
                elif not counts.get("authorization") and not any(
                    x["question"] == "lender" for x in d.get("internal_requests", [])
                ):
                    add("authorization", ["insurance"], premium)
            terms = [
                name for name in ("rate", "months", "schedule") if name in findings
            ]
            if terms:
                add("terms", terms, [ref for name in terms for ref in links[name]])
            if "residual" in findings or meaning.get("different_credit"):
                refs = next(
                    (x["locators"] for x in r["links"] if x["name"] == "residual"), []
                )
                add(
                    "receipt",
                    ["residual"] if "residual" in findings else ["reported_credit"],
                    refs,
                )
            if r["checks"]["premium"] == "mismatch":
                add("policy_record", ["insurance"], links.get("insurance"), "analyst")
            if "fee" in findings:
                add("fee_record", ["fee"], links["fee"], "analyst")
        return {"candidates": candidates}

    def choose(s):
        default = next(
            (x["id"] for x in s["candidates"] if x["owner"] == "borrower"), None
        )
        step = default or next((x["id"] for x in s["candidates"]), "review")
        reason = ""
        if model["model"] == "deterministic-fallback":
            reason = "Model unavailable or invalid. Deterministic routing."
        elif not reply and (model["next"] != "review" or step != "review"):
            proposed = next(
                (
                    x
                    for x in s["candidates"]
                    if x["id"] == model["next"] and x["owner"] == "borrower"
                ),
                None,
            )
            if proposed and any(
                ref["id"] in model["evidence"] for ref in proposed["refs"]
            ):
                step = proposed["id"]
            else:
                reason = "The suggested step lacks a supported request or citation."
        if d.get("asked", 0) >= 3 and findings:
            reason = "Borrower question budget exhausted. Staff review required."
        return {"selected": step, "override": reason}

    def validate(s):
        for candidate in s["candidates"]:
            for ref in candidate["refs"]:
                if locate(d["docs"], ref["document"], ref["field"]) != ref:
                    return {
                        "selected": "review",
                        "candidates": [],
                        "override": "Stale evidence",
                        "validation": "rejected",
                    }
        return {"validation": "accepted"}

    def persist(s):
        return {
            "decision": {
                **s,
                "baseline": baseline,
                "mode": d["planner_mode"],
                "run": d["run"],
                "snapshot": d["snapshot"],
                "model": model["model"],
                "remaining": max(0, 3 - d.get("asked", 0)),
            }
        }

    g = StateGraph(State)
    last = START
    for name, node in (
        ("interpret", read),
        ("affected_findings", affected),
        ("generate", generate),
        ("choose", choose),
        ("validate", validate),
        ("persist", persist),
    ):
        g.add_node(name, node)
        g.add_edge(last, name)
        last = name
    g.add_edge(last, END)
    return g.compile().invoke({"meaning": {}})["decision"]


def route(d, reply, legacy):
    if d.get("planner_mode", "off") == "off" or "checks" not in d["result"]:
        return legacy
    try:
        decision = plan(d, reply, legacy[0] if legacy else "review")
    except (ValueError, KeyError, TypeError):
        decision = {
            "mode": d["planner_mode"],
            "meaning": {},
            "validation": "rejected",
            "selected": "review",
            "override": "Evidence validation failed. Staff review required.",
            "candidates": [],
            "run": d["run"],
            "snapshot": d["snapshot"],
        }
        d["review_note"] = decision["override"]
    d["plan"] = decision
    if d["planner_mode"] == "shadow":
        return legacy
    if decision["meaning"].get("different_credit"):
        d["credit_conflict"] = decision["meaning"]["request"]
    for candidate in decision["candidates"]:
        if candidate["owner"] != "analyst":
            continue
        step = candidate["id"]
        request = {
            "question_id": uuid4().hex,
            "generation": allocate(d),
            "question": step,
            "owner": "analyst",
            "affected": candidate["findings"],
            "explanation": PROMPTS[step],
        }
        d.setdefault("internal_requests", []).append(request)
        d.setdefault("new_internal", []).append(request)
    step = decision["selected"]
    chosen = next((x for x in decision["candidates"] if x["id"] == step), None)
    if chosen and chosen["owner"] == "borrower":
        return step, prompt(step, d["result"]), chosen["findings"]
    return None
