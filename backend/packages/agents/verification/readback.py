from decimal import Decimal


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
            and all(e["loan"] == p["loan"] and e["currency"] == "INR" for e in entries)
            and len(original) == len(matching) == 1
            and len(entries) == 2
            and total == Decimal(p["expected"])
        )
    return dict(ok=ok, operation=op, entries=entries, total=str(total))
