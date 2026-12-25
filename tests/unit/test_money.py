import pytest

from backend.packages.ai_gateway.schemas.documents import normalize, parse
from backend.packages.financial_engine.reconcile import reconcile
from datasets.generate import root, titles


def test_money():
    ref = "DEMO-MSME-001"
    docs = {
        k: parse((root / "disputed" / f"{k}.pdf").read_bytes(), k, ref, k, "a")
        for k in titles
    }

    def calc():
        return reconcile(docs, ref)

    r = calc()
    assert [
        r[k] for k in ["deductions", "itemized", "residual", "variance", "review"]
    ] == ["45000.00", "45000.00", "0.00", "10000.00", "35000.00"]
    docs["statement"]["fields"]["credit"]["value"] = "1000001.00"
    assert calc()["deductions"] == "-1.00"
    for key, value in [
        ("transaction", ["a", "b"]),
        ("currency", "USD"),
        ("loan", "X"),
        ("credit", None),
    ]:
        field = docs["statement"]["fields"][key]
        old = field["value"]
        field["value"] = value
        assert calc()["review"] is None
        field["value"] = old
    del docs["statement"]
    assert calc()["review"] is None
    for v in ("10,000,00", "1.001", "8%", ""):
        with pytest.raises(ValueError):
            normalize("fee", v)
