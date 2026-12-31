import json
from pathlib import Path

from reportlab.pdfgen.canvas import Canvas

root = Path("datasets/synthetic_documents")
titles = {
    "sanction": "Sanction letter",
    "kfs": "Key Facts Statement",
    "agreement": "Loan agreement",
    "insurance": "Insurance schedule",
    "statement": "Disbursement statement",
    "schedule": "Repayment schedule",
}


def generate():
    for n, variant in enumerate(["disputed", "clean", "ambiguous"], 1):
        path = root / variant
        path.mkdir(parents=True, exist_ok=True)
        ref = f"DEMO-MSME-{n:03}"
        clean = n == 2
        fee = "10,000.00" if clean else "20,000.00"
        premium = "0.00" if clean else "25,000.00"
        terms = {"rate": "11.50%", "months": "36"}
        docs = {
            "sanction": dict(principal="10,00,000.00", basis="Fixed", **terms),
            "kfs": dict(fee="10,000.00", **terms),
            "agreement": dict(fee=fee, **terms),
            "insurance": {"premium": premium},
            "statement": {
                "transaction": f"TXN-{n}",
                "fee": fee,
                "premium": premium,
                "credit": ["9,55,000.00", "9,90,000.00", "Unreadable"][n - 1],
            },
            "schedule": {"instalments": "36"},
        }
        expected = {}
        for kind, values in docs.items():
            pdf = Canvas(str(path / f"{kind}.pdf"), invariant=True)
            pdf.setFillColorRGB(0.04, 0.17, 0.21)
            pdf.rect(0, 710, 600, 140, fill=1)
            pdf.setFillColorRGB(1, 1, 1)
            pdf.setFont("Helvetica", 12)
            pdf.drawString(44, 795, "SAKSHI DEMO BANK     /     MSME TERM LOANS")
            pdf.setFont("Helvetica-Bold", 26)
            pdf.drawString(44, 742, titles[kind])
            pdf.setFillColorRGB(0.04, 0.17, 0.21)
            pdf.setFont("Helvetica", 15)
            expected[kind] = {}
            for i, (k, v) in enumerate(
                dict(loan=ref, date="2026-12-01", currency="INR", **values).items()
            ):
                line = f"{k.title()}: {v}"
                pdf.drawString(44, 650 - i * 52, line)
                pdf.setStrokeColorRGB(0.8, 0.85, 0.85)
                pdf.line(44, 634 - i * 52, 545, 634 - i * 52)
                val = None if v == "Unreadable" else v.replace(",", "").rstrip("%")
                expected[kind][k] = {
                    "page": 1,
                    "version": 1,
                    "text": line,
                    "value": val,
                }
            pdf.setFont("Helvetica", 11)
            pdf.drawString(
                44,
                110,
                "Final amounts include all charges. Synthetic record for demonstration only.",
            )
            pdf.drawString(
                44,
                65,
                "Evidra AI    /    Synthetic fixture                                       Page 1 of 1",
            )
            pdf.save()
        (root.parent / "evaluation" / f"{variant}.json").write_text(
            json.dumps(
                {
                    "fields": expected,
                    "authorization": None,
                    "review": ["35000.00", "0.00", None][n - 1],
                    "findings": [
                        ["fee", "insurance"],
                        [],
                        ["fee", "insurance", "incomplete"],
                    ][n - 1],
                    "next": ["authorization", "review", "review"][n - 1],
                    "state": ["AwaitingEvidence", "Review", "Review"][n - 1],
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    generate()
