import pytest
from conftest import drain, post, proposal, tick


@pytest.mark.parametrize(
    "fault,status",
    [
        ("timeout", "verified"),
        ("normal", "verified"),
        ("delayed", "verified"),
        ("incorrect", "exception"),
        ("rejected", "failed"),
    ],
)
def test_execute(client, fault, status):
    x = client
    p, path, args = proposal(x, fault=fault)
    assert post(x, path, decision="approve", **args).status_code == 200
    tick()
    tick()
    if fault == "timeout":
        assert x.get(p).json()["data"]["actions"][0]["status"] == "unknown"
    drain()
    row = x.get(p).json()
    assert row["status"] == "Review"
    v = row["data"]["actions"][0]
    assert v["status"] == status
    if status == "verified":
        assert v["verification"]["total"] == "965000.00"
        assert sorted(e["amount"] for e in v["verification"]["entries"]) == [
            "10000.00",
            "955000.00",
        ]
    assert (
        post(
            x,
            p + "/closure",
            version=row["version"],
            dispositions={"fee": "adjusted", "insurance": "adjusted"},
            reason="reviewed both issues",
        ).status_code
        == 409
    )


def test_task(client):
    x = client
    p, path, args = proposal(x, "review_task")
    post(x, path, decision="approve", **args)
    drain()
    row = x.get(p).json()
    assert row["status"] == "Review"
    assert (
        row["data"]["actions"][0]["verification"]["operation"]["assignee"] == "reviewer"
    )


def test_portfolio(client):
    x = client
    _p, path, args = proposal(x)
    post(x, path, decision="approve", **args)
    drain()
    assert x.get("portfolio").json() == {
        "currency": "INR",
        "review": "25000.00",
        "verified": "10000.00",
        "deductions": "45000.00",
        "incomplete": 0,
    }
    x.headers["x-role"] = "borrower"
    assert x.get("portfolio").status_code == 403
