from decimal import Decimal as D


def reconcile(docs, loan):
    required = ("sanction", "kfs", "agreement", "insurance", "statement", "schedule")

    def incomplete(reason):
        return dict(
            currency="INR",
            review=None,
            findings=["incomplete"],
            reason=reason,
            links=[],
        )

    values = {}
    for kind in required:
        doc = docs.get(kind, {})
        if doc.get("status") != "ready":
            return incomplete(kind + " needs review")
        v = {k: f["value"] for k, f in doc["fields"].items()}
        if v["loan"] != loan or v["currency"] != "INR" or None in v.values():
            return incomplete("Unmatched terms")
        values[kind] = v
    s, k, a, i, b, p = [values[key] for key in required]
    if b.get("split") or isinstance(b["transaction"], list):
        return incomplete("Split disbursement")
    principal, credit, fee, premium, listed = map(
        D, [s["principal"], b["credit"], b["fee"], b["premium"], k["fee"]]
    )
    variance = fee - listed
    residual = principal - credit - fee - premium
    findings = []
    links = []

    def check(name, flag, *refs):
        ids = [docs[kind]["fields"][key]["id"] for kind, key in refs]
        if flag:
            findings.append(name)
        links.append(
            dict(name=name, relation="contradicts" if flag else "supports", facts=ids)
        )

    check(
        "fee",
        variance or D(a["fee"]) != listed,
        ("kfs", "fee"),
        ("agreement", "fee"),
        ("statement", "fee"),
    )
    check(
        "insurance",
        premium or D(i["premium"]) != premium,
        ("insurance", "premium"),
        ("statement", "premium"),
        ("kfs", "loan"),
    )
    for field in ["rate", "months"]:
        check(
            field,
            len({t[field] for t in (s, k, a)}) > 1,
            *[(n, field) for n in required[:3]],
        )
    check(
        "schedule",
        p["instalments"] != s["months"],
        ("schedule", "instalments"),
        ("sanction", "months"),
    )
    check(
        "residual",
        residual,
        ("sanction", "principal"),
        ("statement", "fee"),
        ("statement", "premium"),
        ("statement", "credit"),
    )
    return dict(
        currency="INR",
        findings=findings,
        links=links,
        charges=[
            dict(id=b["transaction"] + "." + key, amount=b[key])
            for key in ("fee", "premium")
        ],
        **{
            key: format(value, ".2f")
            for key, value in dict(
                principal=principal,
                expected=principal - listed,
                credit=credit,
                deductions=principal - credit,
                itemized=fee + premium,
                residual=residual,
                variance=variance,
                review=max(variance, D(0)) + premium,
                fee=fee,
                premium=premium,
            ).items()
        },
    )
