from decimal import Decimal as D

from backend.packages.shared.locators import disclosure, locate


def previous(docs, loan, *, legacy=False):
    evidence = (
        {}
        if legacy
        else {"disclosure": disclosure(docs, loan), "authorization": "unknown"}
    )
    required = ("sanction", "kfs", "agreement", "insurance", "statement", "schedule")

    def incomplete(reason):
        return {
            **evidence,
            "currency": "INR",
            "review": None,
            "findings": ["incomplete"],
            "reason": reason,
            "links": [],
        }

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
    if p.get("frequency") not in (None, "Monthly") or a.get("amendment") not in (
        None,
        "NONE",
    ):
        return incomplete("Repayment frequency or contract amendment requires review")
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
        refs = list(refs)
        if name == "insurance":
            if legacy:
                refs.append(("kfs", "loan"))  # Reproduce pre-Phase 2 checkpoints only.
            elif "coverage" in evidence["disclosure"]:
                refs.append(("kfs", "disclosure"))
        ids = [docs[kind]["fields"][key]["id"] for kind, key in refs]
        if flag:
            findings.append(name)
        links.append(
            {
                "name": name,
                "relation": "contradicts" if flag else "supports",
                "facts": ids,
            }
        )

        if not legacy:
            links[-1]["locators"] = [locate(docs, kind, key) for kind, key in refs]
            if (
                name == "insurance"
                and flag
                and D(i["premium"]) == premium
                and evidence["disclosure"]["state"] != "contradictory"
            ):
                links[-1]["relation"] = "requires_review"

    check(
        "fee",
        variance or D(a["fee"]) != listed,
        ("kfs", "fee"),
        ("agreement", "fee"),
        ("statement", "fee"),
    )
    check(
        "insurance",
        premium
        or D(i["premium"]) != premium
        or (not legacy and evidence["disclosure"]["state"] == "contradictory"),
        ("insurance", "premium"),
        ("statement", "premium"),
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
        **evidence,
        currency="INR",
        findings=findings,
        links=links,
        charges=[
            {"id": b["transaction"] + "." + key, "amount": b[key]}
            for key in ("fee", "premium")
        ],
        **{
            key: format(value, ".2f")
            for key, value in {
                "principal": principal,
                "expected": principal - listed,
                "credit": credit,
                "deductions": principal - credit,
                "itemized": fee + premium,
                "residual": residual,
                "variance": variance,
                "review": max(variance, D(0)) + premium,
                "fee": fee,
                "premium": premium,
            }.items()
        },
    )


def reconcile(docs, loan, *, legacy=False):
    if legacy:
        return previous(docs, loan, legacy=True)
    required = {
        "sanction": ("principal", "months", "rate", "basis"),
        "agreement": ("fee", "months", "rate"),
        "kfs": ("fee", "months", "rate"),
        "insurance": ("premium",),
        "statement": ("credit", "fee", "premium", "transaction"),
        "schedule": ("instalments",),
    }
    values = {}
    missing = []
    for kind, keys in required.items():
        doc = docs.get(kind, {})
        fields = {k: f.get("value") for k, f in doc.get("fields", {}).items()}
        if (
            doc.get("status") not in ("ready", "review")
            or fields.get("loan") != loan
            or fields.get("currency") != "INR"
            or fields.get("split")
            or isinstance(fields.get("transaction"), list)
        ):
            fields = {}
        if (
            doc.get("status") != "ready"
            or any(fields.get(k) is None for k in (*keys, "date"))
            or None in fields.values()
        ):
            missing.append(kind)
        values[kind] = fields

    checks, links, findings = {}, [], []
    insufficient = "insufficient evidence"
    na = "not applicable"
    coverage = disclosure(docs, loan)
    result = {
        "currency": "INR",
        "checks": checks,
        "links": links,
        "findings": findings,
        "authorization": "unknown",
        "disclosure": coverage,
        "review": None,
        "remedy": None,
    }

    def check(name, refs, differs, *, issue=None, review=False):
        inputs = [values[k].get(field) for k, field in refs]
        if None in inputs:
            checks[name] = insufficient
            return
        mismatch = bool(differs(*inputs))
        checks[name] = "mismatch" if mismatch else "matched"
        locators = [locate(docs, k, f) for k, f in refs]
        links.append(
            {
                "name": issue or name,
                "facts": [loc["id"] for loc in locators],
                "locators": locators,
                "relation": "contradicts"
                if mismatch
                else "requires_review"
                if review
                else "supports",
            }
        )
        if mismatch or review:
            findings.append(issue or name)

    def different(*items):
        return len(set(items)) > 1

    b = values["statement"]
    check("fee", [(k, "fee") for k in ("kfs", "agreement", "statement")], different)
    positive = D(b["premium"]) > 0 if b.get("premium") is not None else None
    result["positive_premium"] = positive
    refs = [("insurance", "premium"), ("statement", "premium")]
    if "coverage" in coverage:
        refs.append(("kfs", "disclosure"))
    state = coverage["state"]
    check(
        "premium",
        refs,
        lambda a, b, *_: D(a) != D(b),
        issue="insurance",
        review=positive or state == "contradictory",
    )
    checks["disclosure"] = (
        "matched"
        if state == "matched"
        else "mismatch"
        if state == "contradictory" or (state == "absent" and positive)
        else na
        if positive is False
        else insufficient
    )
    checks["consent"] = na if positive is False else insufficient
    for field in ("rate", "months"):
        check(field, [(k, field) for k in ("sanction", "kfs", "agreement")], different)
    frequency = values["schedule"].get("frequency")
    if frequency == "Monthly":
        check(
            "schedule",
            [
                ("schedule", "instalments"),
                ("sanction", "months"),
                ("schedule", "frequency"),
            ],
            lambda a, b, _: a != b,
        )
    else:
        checks["schedule"] = na if frequency else insufficient
    check(
        "residual",
        [
            ("sanction", "principal"),
            ("statement", "fee"),
            ("statement", "premium"),
            ("statement", "credit"),
        ],
        lambda p, f, i, c: D(p) - D(f) - D(i) - D(c),
    )
    if (
        missing
        or frequency not in (None, "Monthly")
        or values["agreement"].get("amendment") not in (None, "NONE")
    ):
        result["reason"] = (
            missing[0] + " needs review"
            if missing
            else "Repayment frequency or contract amendment requires review"
        )
        findings.append("incomplete")
        return result

    principal, credit, fee, premium, listed = map(
        D,
        [
            values["sanction"]["principal"],
            b["credit"],
            b["fee"],
            b["premium"],
            values["kfs"]["fee"],
        ],
    )
    variance = fee - listed
    exposure = max(variance, D(0))
    result["charges"] = [
        {
            "id": b["transaction"] + "." + key,
            "amount": b[key],
            "review": format(amount, ".2f"),
        }
        for key, amount in (("fee", exposure), ("premium", premium))
    ]
    for key, amount in {
        "principal": principal,
        "credit": credit,
        "expected": principal - listed,
        "deductions": principal - credit,
        "itemized": fee + premium,
        "residual": principal - credit - fee - premium,
        "variance": variance,
        "review": exposure + premium,
        "fee": fee,
        "premium": premium,
    }.items():
        result[key] = format(amount, ".2f")
    if (
        variance > 0
        and not set(findings) - {"insurance", "fee"}
        and checks["premium"] == "matched"
        and state != "contradictory"
        and D(values["agreement"]["fee"]) == fee
        and all(
            f.get("origin") != "reported"
            for doc in docs.values()
            for f in doc["fields"].values()
        )
    ):
        result["remedy"] = result["variance"]
    return result
