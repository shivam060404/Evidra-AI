from decimal import Decimal

from backend.api.app.core.db import fetch, ledger, operations, select, uid


class Sandbox:
    def __init__(self, c, row):
        self.c = c
        self.scope = {"tenant": row["tenant"], "cid": row["id"]}
        self.loan = row["data"]["loan"]

    def list_transactions(self):
        return [
            dict(r, amount=format(r.amount, ".2f"))
            for r in fetch(self.c, ledger, self.scope["tenant"], self.scope["cid"])
        ]

    def read_loan(self):
        return {"loan": self.loan, "entries": self.list_transactions()}

    def seed(self, amount):
        if not self.list_transactions():
            self.c.execute(
                ledger.insert().values(
                    **self.scope,
                    id=uid(),
                    operation="original:" + self.scope["cid"],
                    amount=Decimal(amount),
                    currency="INR",
                    loan=self.loan,
                )
            )

    def get_operation(self, key):
        return self.c.scalar(
            select(operations.c.data).where(
                operations.c.tenant == self.scope["tenant"],
                operations.c.cid == self.scope["cid"],
                operations.c.id == key,
            )
        )

    def submit(self, p):
        key = p["key"]
        prior = self.get_operation(key)
        if prior:
            return prior
        if p["fault"] == "rejected":
            return None
        record = {
            "key": key,
            "loan": self.loan,
            "kind": p["kind"],
            "id": uid(),
            "currency": "INR",
        }
        if p["kind"] == "adjustment":
            self.c.execute(
                ledger.insert().values(
                    **self.scope,
                    id=record["id"],
                    operation=key,
                    amount=Decimal(p["amount"]),
                    currency="INR",
                    loan=self.loan,
                )
            )
            record["amount"] = p["amount"]
            record["allocations"] = p["allocations"]
            record["snapshot"] = p["snapshot"]
        elif p["kind"] == "review_task":
            record["assignee"] = "reviewer"
        else:
            raise ValueError()
        self.c.execute(operations.insert().values(**self.scope, id=key, data=record))
        return record
