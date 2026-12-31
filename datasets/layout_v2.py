"""Second operator-approved synthetic layout. Generate only in test directories."""

from pathlib import Path

from reportlab.pdfgen.canvas import Canvas

from datasets.generate import titles


def write_record(path: Path, kind, fields):
    pdf = Canvas(str(path), invariant=True)
    lines = ["EVIDRA SYNTHETIC / 2", titles[kind]]
    lines += [
        f"{key.title()} = {value}" for key, value in fields.items() if value is not None
    ]
    lines.append("END RECORD")
    for i, line in enumerate(lines):
        pdf.drawString(60, 755 - i * 36, line)
    pdf.save()


def write_bundle(folder: Path, *, disclosure="NONE"):
    folder.mkdir(parents=True, exist_ok=True)
    common = {"loan": "DEMO-MSME-001", "date": "2026-12-01", "currency": "INR"}
    terms = {"rate": "11.50%", "months": "36"}
    docs = {
        "sanction": {**terms, "principal": "10,00,000.00", "basis": "Fixed"},
        "kfs": {**terms, "fee": "10,000.00", "disclosure": disclosure},
        "agreement": {**terms, "fee": "20,000.00", "amendment": "NONE"},
        "statement": {
            "transaction": "SYN-102",
            "credit": "9,55,000.00",
            "fee": "20,000.00",
            "premium": "25,000.00",
        },
        "schedule": {"instalments": "36", "frequency": "Monthly"},
        "insurance": {"premium": "25,000.00"},
    }
    for kind, fields in docs.items():
        write_record(folder / f"{kind}.pdf", kind, {**common, **fields})
