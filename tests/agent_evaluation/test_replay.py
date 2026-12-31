import json
import time

import pytest
from conftest import investigated

from datasets.generate import root


@pytest.mark.parametrize("variant", ["disputed", "clean", "ambiguous"])
def test_replay(client, variant):
    start = time.monotonic()
    _p, row = investigated(client, variant)
    d = row["data"]
    exp = json.loads((root.parent / "evaluation" / f"{variant}.json").read_text())
    count = 0
    for kind, values in exp["fields"].items():
        for name, f in values.items():
            actual = d["docs"][kind]["fields"][name]
            assert all(actual[k] == v for k, v in f.items())
            count += 1
    for key in ("review", "findings"):
        assert d["result"][key] == exp[key]
    assert d["next"] == exp["next"] and row["status"] == exp["state"]
    print(
        json.dumps(
            {
                "variant": variant,
                "fields": count,
                "mode": d["suggestion"]["model"],
                "usage": d["suggestion"]["usage"],
                "rule": d["rules"][0].get("version"),
                "ms": round((time.monotonic() - start) * 1000),
            }
        )
    )


def test_recorded_host_kfs():
    """Compare the redacted host receipt with labels. This makes no live request."""
    directory = root.parent / "evaluation"
    receipt = json.loads((directory / "recordings/kfs.json").read_text())
    fields = json.loads((directory / "disputed.json").read_text())["fields"]["kfs"]
    assert set(receipt["fields"]) == set(fields)
    for k, item in receipt["fields"].items():
        assert all(item[key] == fields[k][key] for key in ("page", "text", "value"))
        assert 0 < item["confidence"] <= 1
    assert receipt["usage"]["pages_succeeded"] == 1
    assert receipt["usage"]["pages_failed"] == 0
