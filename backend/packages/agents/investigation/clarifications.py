"""Bounded borrower questions. Confirmed replies remain reported evidence."""

from uuid import uuid4

TERMS = {
    "hi-IN": "क्या आपके पास ब्याज दर, ऋण अवधि या किस्तों की संख्या दिखाने वाला नवीनतम समझौता या भुगतान कार्यक्रम है?",
    "en-IN": "Do you have the latest agreement or repayment schedule showing the rate, term or number of installments?",
}
RECEIPT = {
    "hi-IN": "क्या आपके पास खाते में जमा हुई मूल रकम दिखाने वाली बैंक रसीद या स्टेटमेंट है?",
    "en-IN": "Do you have a bank receipt or statement showing the original credit?",
}
REVIEWER = {
    "hi-IN": "समीक्षक को अतिरिक्त जानकारी चाहिए। आपके पास कौन सा ऋण दस्तावेज़ या रसीद उपलब्ध है?",
    "en-IN": "The reviewer needs more evidence. Which loan document or receipt can you provide?",
}


def allocate(data):
    data["request_counter"] = data.get("request_counter", 0) + 1
    return data["request_counter"]


def open_question(data, issue, explanation, affected=None):
    data["generation"] = allocate(data)
    data["affected"] = affected or data["result"]["findings"]
    data["question"] = issue
    data["question_id"] = uuid4().hex
    data["explanation"] = explanation
    data["asked"] = data.get("asked", 0) + 1
    counts = data.setdefault("clarification_counts", {})
    counts[issue] = counts.get(issue, 0) + 1


def current_replies(data):
    return [
        message
        for message in data.get("messages", ())
        if message.get("run") == data["run"]
        and message.get("question") == data["question"]
        and message.get("question_id") == data.get("question_id")
    ]


def next_followup(data, findings, completed):
    """Prioritize a distinct source request and avoid repeating answered questions."""
    counts = data.get("clarification_counts", {})
    if completed not in {"authorization", "terms"} or data.get("asked", 0) >= 3:
        return None
    if set(findings) & {"rate", "months", "schedule"} and not counts.get("terms"):
        return "terms", TERMS
    if "residual" in findings and not counts.get("receipt"):
        return "receipt", RECEIPT
    return None
