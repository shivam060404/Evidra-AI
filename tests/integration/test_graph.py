from conftest import answer, investigated


def test_graph(client):
    p, r = investigated(client)
    assert r["status"] == "AwaitingEvidence"
    new = answer(client, p, r)
    assert new["status"] == "Review" and new["data"]["run"] == r["data"]["run"]
    assert len(new["data"]["messages"]) == 1
    assert "नहीं" in new["data"]["messages"][0]["text"]
