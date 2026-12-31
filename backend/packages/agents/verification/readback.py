from decimal import Decimal


def same_entries(entries, baseline):
    def by_operation(items):
        return {entry["operation"]: entry for entry in items}

    return len(entries) == len(baseline) == len(by_operation(entries)) == len(
        {e["id"] for e in entries}
    ) and by_operation(entries) == by_operation(baseline)


def baseline_valid(entries, row, original, previous):
    return (
        all(
            e["loan"] == row["data"]["loan"]
            and e["currency"] == "INR"
            and e["tenant"] == row["tenant"]
            and e["cid"] == row["id"]
            for e in entries
        )
        and sum(
            e["operation"] == "original:" + row["id"] and e["amount"] == original
            for e in entries
        )
        == 1
        and (
            same_entries(entries, previous)
            if previous is not None
            else len(entries) == 1
        )
    )


def verify(bank, p, attempt):
    op = bank.get_operation(p["key"])
    if not op or (p["fault"] == "delayed" and attempt < 2):
        return None
    loan = bank.read_loan()
    entries = loan["entries"]
    if p["fault"] == "incorrect":
        if p["kind"] == "adjustment":
            for entry in entries:
                if entry["operation"] == p["key"]:
                    entry["amount"] = "0.00"
        else:
            op = dict(op, assignee="unknown")
    ok = (
        all(op[k] == p[k] for k in ["key", "loan", "currency", "kind"])
        and loan["loan"] == p["loan"]
    )
    total = sum((Decimal(e["amount"]) for e in entries), Decimal("0.00"))
    if p["kind"] == "review_task":
        ok = ok and op["assignee"] == p["expected"]
    else:
        original = [
            e
            for e in entries
            if e["operation"] == "original:" + p["case"]
            and e["amount"] == p["original"]
        ]
        matching = [
            e
            for e in entries
            if e["operation"] == p["key"]
            and e["id"] == op["id"]
            and e["amount"] == p["amount"]
        ]
        ok = (
            ok
            and op["amount"] == p["amount"]
            and (
                "allocations" not in p
                or (
                    op.get("allocations") == p["allocations"]
                    and op.get("snapshot") == p["snapshot"]
                )
            )
            and all(e["loan"] == p["loan"] and e["currency"] == "INR" for e in entries)
            and len(original) == len(matching) == 1
            and len({e["id"] for e in entries}) == len(entries)
            and all(
                e["tenant"] == p["tenant"] and e["cid"] == p["case"] for e in entries
            )
            and same_entries(
                [e for e in entries if e["operation"] != p["key"]],
                p.get("before", original),
            )
            and len(entries) == len(p.get("before", original)) + 1
            and total
            - sum((Decimal(e["amount"]) for e in p.get("before", original)), Decimal(0))
            == Decimal(p["amount"])
            and total == Decimal(p["expected"])
        )
    return {"ok": ok, "operation": op, "entries": entries, "total": str(total)}
