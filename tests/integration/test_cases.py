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


def test_demo_reset_revokes_prior_cookie(client):
    case = post(client, "cases", variant="clean").json()
    old = client.cookies["fs"]
    response = post(client, "session?reset=true")
    assert response.status_code == 200 and client.cookies["fs"] != old
    assert client.get("cases/" + case["id"]).status_code == 404
    assert (
        client.get("cases/" + case["id"], headers={"Cookie": "fs=" + old}).status_code
        == 401
    )
