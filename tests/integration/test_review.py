from conftest import drain, post, proposal


def test_rejection(client):
    x = client
    p, path, args = proposal(x)
    assert post(x, path, decision="reject", **args).status_code == 200
    assert post(x, path, decision="approve", **args).status_code == 409
    drain()
    assert x.get(p).json()["data"]["actions"][0]["status"] == "rejected"


def test_invalidation(client):
    x = client
    p, path, args = proposal(x)
    x.headers["x-role"] = "analyst"
    assert post(x, path, decision="approve", **args).status_code == 403
    x.headers["x-role"] = "reviewer"
    assert post(x, path, decision="approve", **args).status_code == 200
    x.headers["x-role"] = "analyst"
    assert (
        post(
            x,
            p + "/corrections",
            version=args["version"] + 1,
            kind="agreement",
            field="fee",
            value="21000",
            reason="Revised evidence",
        ).status_code
        == 200
    )
    assert x.get(p).json()["data"]["actions"][0]["status"] == "invalidated"
