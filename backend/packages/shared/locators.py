"""Resolve references only from the current, already scoped source set."""

from decimal import Decimal


def locate(docs, kind, field):
    doc = docs[kind]
    item = doc["fields"][field]
    purpose = {
        ("statement", "premium"): "premium_deduction",
        ("insurance", "premium"): "scheduled_premium",
        ("kfs", "disclosure"): "premium_disclosure",
        ("statement", "fee"): "fee_deduction",
        ("kfs", "fee"): "quoted_fee",
        ("agreement", "fee"): "contract_fee",
        ("statement", "credit"): "net_credit",
        ("sanction", "principal"): "principal",
        ("schedule", "instalments"): "schedule_count",
    }.get((kind, field))
    if field in {"months", "rate", "frequency", "amendment"}:
        purpose = "contract_" + field
    if (
        not purpose
        or item.get("page") != 1
        or item.get("version", 1) != doc.get("version", 1)
    ):
        raise ValueError("Unscoped financial evidence")
    return {
        "id": item["id"],
        "document": kind,
        "document_id": doc.get("id"),
        "version": doc.get("version", 1),
        "fact_revision": item.get("fact_revision", 1),
        "page": item["page"],
        "field": field,
        "purpose": purpose,
        "origin": item.get("origin", "unknown"),
    }


def disclosure(docs, loan):
    doc = docs.get("kfs", {})
    fields = doc.get("fields", {})
    entry = fields.get("disclosure")
    unknown = {"state": "unknown"}
    if (
        doc.get("format_version") != 2
        or not doc.get("id")
        or not entry
        or fields.get("loan", {}).get("value") != loan
        or fields.get("currency", {}).get("value") != "INR"
    ):
        return unknown
    if entry.get("value") is None:
        return (
            {"state": "unreadable"} if entry.get("local") == "unreadable" else unknown
        )
    if (
        entry.get("origin") != "extracted"
        or entry.get("local") != "readable"
        or not entry.get("text")
        or (doc.get("mode") == "live" and entry.get("provider") != "matched")
    ):
        return unknown
    coverage = locate(docs, "kfs", "disclosure")
    if entry["value"] == "NONE":
        # Explicit negative in this section only. Missing OCR text never proves absence.
        return {"state": "absent", "coverage": coverage}
    statement = docs.get("statement", {}).get("fields", {})
    premium = statement.get("premium", {}).get("value")
    state = "listed"
    if (
        premium is not None
        and statement["premium"].get("origin") == "extracted"
        and fields.get("date", {}).get("value") is not None
        and fields["date"]["value"] == statement.get("date", {}).get("value")
        and statement.get("loan", {}).get("value") == loan
        and statement.get("currency", {}).get("value") == "INR"
    ):
        state = (
            "matched"
            if Decimal(entry["value"]) == Decimal(premium)
            else "contradictory"
        )
    return {"state": state, "coverage": coverage}
