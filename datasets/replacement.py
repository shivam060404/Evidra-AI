"""Build the approved synthetic replacement for isolated replay tests."""

from pathlib import Path

from reportlab.pdfgen.canvas import Canvas


def agreement(catalog: Path):
    approved = catalog / "DEMO-MSME-001/agreement/new.pdf"
    approved.parent.mkdir(parents=True, exist_ok=True)
    pdf = Canvas(str(approved), invariant=True)
    for i, line in enumerate(
        [
            "Loan agreement",
            "Loan: DEMO-MSME-001",
            "Currency: INR",
            "Date: 2026-12-01",
            "Months: 36",
            "Rate: 11.50%",
            "Fee: 21,500.00",
        ]
    ):
        pdf.drawString(60, 720 - 24 * i, line)
    pdf.save()
    return approved


if __name__ == "__main__":
    from datasets.layout_v2 import write_record

    catalog = Path(".data/replay-catalog")
    loan = "DEMO-MSME-001"
    for folder in ("kfs", "attachments"):
        (catalog / loan / folder).mkdir(parents=True, exist_ok=True)
    write_record(
        catalog / loan / "kfs" / "revised.pdf",
        "kfs",
        {
            "loan": loan,
            "currency": "INR",
            "date": "2026-12-01",
            "rate": "11.50%",
            "months": "36",
            "fee": "10,000.00",
            "disclosure": "NONE",
        },
    )
    write_record(
        catalog / loan / "attachments" / "statement.pdf",
        "statement",
        {
            "loan": loan,
            "currency": "INR",
            "date": "2026-12-01",
            "transaction": "DEMO-RECEIPT",
            "credit": "9,55,000.00",
            "fee": "20,000.00",
            "premium": "25,000.00",
        },
    )
    schedule = catalog / "DEMO-MSME-002/schedule"
    schedule.mkdir(parents=True, exist_ok=True)
    for count in ("35", "36"):
        write_record(
            schedule / f"{count}.pdf",
            "schedule",
            {
                "loan": "DEMO-MSME-002",
                "currency": "INR",
                "date": "2026-12-01",
                "frequency": "Monthly",
                "instalments": count,
            },
        )
    print(agreement(catalog).resolve())
