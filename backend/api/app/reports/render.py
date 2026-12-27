from decimal import Decimal
from html import escape


def safe(value):
    return escape(str(value if value is not None else "Unknown"))


def table(headers, rows):
    return (
        "<table><thead><tr>"
        + "".join("<th>" + safe(h) + "</th>" for h in headers)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join("<td>" + safe(x) + "</td>" for x in row) + "</tr>"
            for row in rows
        )
        + "</tbody></table>"
    )


def render(d, role, version):
    title = f"Evidra AI · {safe(d['loan'])} / v{version}"
    parts = [
        f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>
 <style>body{{max-width:920px;margin:3rem auto;padding:1em;color:#153547;font:15px/1.6 system-ui;overflow-wrap:anywhere}}
 h1,h2{{color:#066959}}h2{{margin-top:2em}}th,td{{text-align:left;border-bottom:1px solid #cbdadd;padding:.6em;vertical-align:top}}
 table{{width:100%;table-layout:fixed}}th{{background:#edf7f6}}tr{{break-inside:avoid}}small{{color:#486479}}</style>
 <header>EVIDRA AI / SYNTHETIC SANDBOX / {safe(d.get("suggestion", {}).get("model", "unknown"))}</header><h1>{title}</h1>
 <strong>{safe(d["status"])}</strong> · Snapshot {safe(d["snapshot"])}
 <p>This report makes no determination of liability or entitlement.</p>"""
    ]
    for text in d.get("explanation", {}).values():
        parts.append(f"<p>{safe(text)}</p>")
    for msg in d["messages"]:
        parts.append("<p>Reported by borrower · " + safe(msg["text"]) + "</p>")
    if role != "borrower":
        r = d["result"]
        parts.append("<h2>Reconciliation · INR</h2>")
        if r["review"] is None:
            parts.append(safe(r["reason"]))
        else:
            items = [
                ("Sanctioned principal", "principal"),
                ("Expected net per KFS", "expected"),
                ("Original credit", "credit"),
                ("Gross less credit", "deductions"),
                ("Fee plus insurance", "itemized"),
                ("Arithmetic residual", "residual"),
                ("Processing variance", "variance"),
                ("Flagged for review at intake", "review"),
            ]
            parts.append(
                table(
                    ["Measure", "INR"],
                    [(label, format(Decimal(r[k]), ",.2f")) for label, k in items],
                )
            )
        parts.append("<h2>Source register</h2>")
        for kind, doc in d["docs"].items():
            parts.append(
                f"<h3>{safe(kind.title())} · v{safe(doc.get('version', 1))} · page 1</h3><small>{safe(doc['id'])}</small>"
            )
            parts.append(
                table(
                    ["Passage", "Value", "Origin", "Confidence", "Source ID"],
                    [
                        (
                            f["text"]
                            if f["origin"] != "reported"
                            else f"Correction to {f['supersedes']['value']} · {f['reason']}",
                            f["value"],
                            f["origin"] + " · " + f["actor"],
                            f"{f['confidence']:.1%}"
                            if f.get("confidence") is not None
                            else "—",
                            f["id"],
                        )
                        for f in doc.get("fields", {}).values()
                    ],
                )
            )
        parts.append("<h2>Evidence relationships</h2>")
        parts.append(
            table(
                ["Comparison", "Relationship", "Facts"],
                [
                    (link["name"], link["relation"], " / ".join(link["facts"]))
                    for link in r["links"]
                ],
            )
        )
        if d.get("document_history"):
            parts.append("<h2>Prior source versions</h2>")
            parts.append(
                table(
                    ["Source ID", "Original version", "Last extraction state"],
                    [
                        (doc_id, doc.get("version", 1), doc["status"])
                        for doc_id, doc in d["document_history"].items()
                    ],
                )
            )
        if d.get("escalation"):
            summary = d["escalation"]
            parts.append("<h2>Open findings</h2>")
            parts.append("<p>" + safe(summary["reason"]) + "</p>")
            parts.append(
                table(
                    ["Finding", "Disposition"],
                    [
                        (
                            finding,
                            d.get("closure", {})
                            .get("dispositions", {})
                            .get(finding, "Staff review required"),
                        )
                        for finding in summary["findings"]
                    ],
                )
            )
        parts.append("<h2>RBI review questions</h2>")
        for rule in d["rules"]:
            parts.append(
                f"<p>{safe(rule.get('id'))} · {safe(rule.get('version'))} · {safe(rule['status'])}<br>{safe(rule.get('summary'))}<br><small>{safe(rule.get('url'))}</small></p>"
            )
        parts.append(
            "<p>Separate KFS acknowledgement is absent. Insurance authorization remains unverified where applicable.</p><h2>Decisions and independent read-back</h2>"
        )
        if not d["actions"]:
            parts.append("No operation proposed.")
        for action in d["actions"]:
            p = action["payload"]
            decision = action.get("decision", {})
            parts.append(
                f"<h3>{safe(p['kind'])} · {safe(action['status'])}</h3><small>{safe(p['key'])}</small><p>Proposed amount {safe(p['amount'])} · Expected {safe(p['expected'])}</p><p>{safe(decision.get('reviewer'))} · {safe(decision.get('reason'))}</p>"
            )
            if "verification" in action:
                v = action["verification"]
                parts.append(
                    f"<p>Verified · {safe(v['ok'])} / Total INR {safe(v.get('total'))} / Assignee {safe(v.get('operation', {}).get('assignee'))}</p>"
                )
                parts.append(
                    table(
                        ["Transaction", "Operation", "INR"],
                        [
                            (e["id"], e["operation"], e["amount"])
                            for e in v.get("entries", [])
                        ],
                    )
                )
        if d.get("closure"):
            close = d["closure"]
            parts.append(
                "<h2>Disposition</h2>"
                + safe(close["reason"])
                + table(["Finding", "Outcome"], close["dispositions"].items())
            )
    return "".join(parts) + "</html>"
