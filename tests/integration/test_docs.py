from conftest import opened, post


def test_docs(client):
    x = client
    p, r = opened(x)
    assert r["version"] == 8
    assert post(x, p + "/documents", version=1).status_code == 409
    assert post(x, p + "/documents", version=8).json()["jobs"] == r["data"]["jobs"]
    for d in r["data"]["docs"].values():
        path = "documents/" + d["id"]
        assert x.get(path + "/file").content.startswith(b"%PDF")
        assert x.get(path + "/extraction").json()["status"] == "ready"
    x.headers["x-bank"] = "Nila Bank"
    assert x.get(path + "/file").status_code == 404
