from decimal import Decimal


def portfolio(rows):
    """Shared source components count once. Distinct ledger operations remain distinct."""
    charges, exposure, verified = {}, {}, {}
    covered = {}
    incomplete = 0
    for row in rows:
        d = row.data
        result = d.get("result", {})
        fee = None
        if result.get("review") is None:
            incomplete += 1
        for item in result.get("charges", []):
            key = (row.tenant, d["loan"], result["currency"], item["id"])
            charges[key] = max(charges.get(key, Decimal(0)), Decimal(item["amount"]))
            if item["id"].endswith(".fee"):
                fee = key
            if row.status != "Closed":
                portion = item.get("review")
                if portion is None:
                    portion = (
                        max(Decimal(result["variance"]), Decimal(0))
                        if key == fee
                        else item["amount"]
                    )
                exposure[key] = max(exposure.get(key, Decimal(0)), Decimal(portion))
        case_paid = Decimal(0)
        for action in d["actions"]:
            payload = action["payload"]
            if action["status"] == "verified" and payload["kind"] == "adjustment":
                verified[payload["key"]] = Decimal(payload["amount"])
                if (
                    fee
                    and payload.get("allocations", {}).get("fee") == payload["amount"]
                    or fee
                    and result.get("remedy") == payload["amount"]
                    and payload["snapshot"] == d.get("snapshot")
                ):
                    case_paid += Decimal(payload["amount"])
        if fee:
            covered[fee] = max(covered.get(fee, Decimal(0)), case_paid)
    return {
        k: format(sum(v, Decimal(0)), ".2f")
        for k, v in {
            "deductions": charges.values(),
            "review": (
                max(Decimal(0), amount - covered.get(key, Decimal(0)))
                for key, amount in exposure.items()
            ),
            "verified": verified.values(),
        }.items()
    } | {"currency": "INR", "incomplete": incomplete}
