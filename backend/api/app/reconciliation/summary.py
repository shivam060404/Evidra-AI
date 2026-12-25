from decimal import Decimal


def portfolio(rows):
    """Count each original transaction component once per case and currency."""
    charges = {}
    verified = Decimal(0)
    review = Decimal(0)
    incomplete = 0
    for row in rows:
        d = row.data
        result = d.get("result", {})
        for item in result.get("charges", []):
            charges[row.id, result["currency"], item["id"]] = Decimal(item["amount"])
        if result.get("review") is None:
            incomplete += 1
        elif row.status != "Closed":
            review += Decimal(result["review"])
        for action in d["actions"]:
            if (
                action["status"] == "verified"
                and action["payload"]["kind"] == "adjustment"
            ):
                verified += Decimal(action["payload"]["amount"])
    return {
        k: format(v, ".2f")
        for k, v in dict(
            deductions=sum(charges.values(), Decimal(0)),
            review=review,
            verified=verified,
        ).items()
    } | dict(currency="INR", incomplete=incomplete)
