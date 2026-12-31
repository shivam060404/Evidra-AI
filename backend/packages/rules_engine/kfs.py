from datetime import date

from backend.packages.retrieval.clauses import lookup


def evaluate(
    result, when, lender="commercial bank", product="MSME term loan", country="IN"
):
    if not all((when, lender, product, country)):
        return [{"status": "review required"}]
    try:
        sanction = date.fromisoformat(when)
    except (TypeError, ValueError):
        return [{"status": "review required"}]
    if (country, lender, product) != (
        "IN",
        "commercial bank",
        "MSME term loan",
    ) or sanction < date(2024, 10, 1):
        return [{"status": "not applicable"}]
    if when < "2026-10-01" or result["review"] is None:
        return [{"status": "review required"}]
    checks = []
    findings = result["findings"]
    for locator, status, names in [
        ("348(1)", "insufficient evidence", ["fee"]),
        (
            "348(4)",
            "insufficient evidence" if "insurance" in findings else "not applicable",
            ["insurance"],
        ),
        (
            "348(5)",
            "conflicting evidence"
            if "fee" in findings
            else "potential issue"
            if "insurance" in findings
            else "satisfied",
            ["fee", "insurance"],
        ),
    ]:
        clause = lookup(locator)
        ids = [
            f
            for link in result["links"]
            if link["name"] in names
            for f in link["facts"]
        ]
        checks.append(
            dict(
                **(clause or {}),
                status=status if clause else "review required",
                evidence=ids,
            )
        )
    return checks
