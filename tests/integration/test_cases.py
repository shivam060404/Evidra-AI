from conftest import post


def test_scope(client):
    x = client
    p = "cases/" + post(x, "cases").json()["id"]
    assert x.get(p).json()["version"] == 1
    assert "Case opened" in x.get(p + "/events").text
    assert not x.get(p + "/events?after=9999").text
    x.headers["x-bank"] = "Nila Bank"
    assert x.get(p).status_code == x.get(p + "/events").status_code == 404
    assert x.get("cases").json() == []
    x.headers["x-role"] = "reviewer"
    assert post(x, "cases").status_code == 403
