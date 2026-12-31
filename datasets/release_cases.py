"""Synthetic release bundles. Keep generated files outside production fixtures."""

from pathlib import Path

from reportlab.pdfgen.canvas import Canvas

from datasets.generate import titles


def write_bundle(
    bundle: Path, *, mismatch: bool, loan: str, statement_credit: str | None = None
):
    bundle.mkdir(parents=True, exist_ok=True)
    signed = {"rate": "13.25%", "months": "30"}
    agreement = {"rate": "14.50%", "months": "27"} if mismatch else signed
    principal, fee, credit = (
        ("6,40,000.75", "7,001.00", "6,32,000.00")
        if mismatch
        else ("5,10,200.00", "5,400.00", "5,04,800.00")
    )
    values = {
        "sanction": dict(principal=principal, basis="Fixed", **signed),
        "kfs": dict(fee=fee, **signed),
        "agreement": dict(fee=fee, **agreement),
        "insurance": {"premium": "0.00"},
        "statement": {
            "credit": statement_credit if statement_credit is not None else credit,
            "fee": fee,
            "premium": "0.00",
            "transaction": "EVAL-NEW",
        },
        "schedule": {"instalments": "28" if mismatch else "30"},
    }
    for kind, fields in values.items():
        if kind == "schedule":
            from datasets.layout_v2 import write_record

            write_record(
                bundle / "schedule.pdf",
                kind,
                dict(
                    currency="INR",
                    date="2026-12-21",
                    loan=loan,
                    frequency="Monthly",
                    **fields,
                ),
            )
            continue
        pdf = Canvas(str(bundle / f"{kind}.pdf"))
        pdf.drawString(72, 760, "Independent synthetic evaluation")
        pdf.drawString(72, 720, titles[kind])
        record = dict(currency="INR", date="2026-12-21", loan=loan, **fields)
        for i, (field, value) in enumerate(reversed(list(record.items()))):
            pdf.drawString(72, 660 - i * 24, f"{field.title()}: {value}")
        pdf.save()
    return values


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    target = parser.parse_args().directory
    if target.exists():
        parser.error("Choose a new directory for the release bundles")
    write_bundle(target / "clean", mismatch=False, loan="DEMO-MSME-002")
    write_bundle(target / "disputed", mismatch=True, loan="DEMO-MSME-001")


if __name__ == "__main__":
    main()
