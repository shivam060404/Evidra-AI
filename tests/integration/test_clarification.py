from base64 import b64encode
from conftest import drain, investigated, post
from backend.api.app.voice import routes
from backend.packages.agents.orchestrator import graph


def test_review_suggestion_cannot_skip_unverified_deduction(client, monkeypatch):
    original = graph.suggest
    monkeypatch.setattr(graph, "suggest", lambda *a: dict(original(*a), next="review"))
    path, row = investigated(client)
    d = row["data"]
    assert d["suggestion"]["next"] == "review"
    assert row["status"] == "AwaitingEvidence" and d["question"] == "authorization"
    assert d["result"]["premium"] in d["explanation"]["hi-IN"]
    assert (
        post(
            client,
            path + "/corrections",
            version=row["version"],
            kind="statement",
            field="fee",
            value="20010",
            reason="New synthetic amount",
        ).status_code
        == 200
    )
    assert (
        post(
            client, path + "/investigations", version=client.get(path).json()["version"]
        ).status_code
        == 202
    )
    drain()
    changed = client.get(path).json()
    assert (
        changed["data"]["run"] != d["run"] and changed["status"] == "AwaitingEvidence"
    )
    client.headers["x-role"] = "borrower"
    assert (
        post(
            client,
            "investigations/" + d["run"] + "/clarifications",
            case=row["id"],
            version=changed["version"],
            text="No evidence",
            language="en-IN",
            confirmed=True,
        ).status_code
        == 409
    )


def test_confirm_only_once(client):
    path, row = investigated(client)
    d = row["data"]
    client.headers["x-role"] = "borrower"
    url = "investigations/" + d["run"] + "/clarifications"
    body = dict(
        case=row["id"],
        version=row["version"],
        text="मुझे 955000 रुपये मिले।",
        language="hi-IN",
        confirmed=True,
    )
    for change in [
        dict(confirmed=False),
        dict(confirmed=1),
        dict(text=" x "),
        dict(recorded=True),
    ]:
        assert post(client, url, **dict(body, **change)).status_code == 422
    headers = {"Idempotency-Key": "reply"}
    first = client.post(url, json=body, headers=headers)
    assert first.status_code == 202
    drain()
    assert client.post(url, json=body, headers=headers).json() == first.json()
    assert post(client, url, **body).status_code == 409
    client.headers["x-role"] = "analyst"
    after = client.get(path).json()["data"]
    assert after["result"] == d["result"] and after["docs"] == d["docs"]
    assert after["run"] == d["run"] and after["asked"] == 1
    assert len(after["messages"]) == 1 and after["messages"][0]["origin"] == "reported"
    assert after["actions"] == [] and "review_note" in after


def test_voice_is_a_draft_only(monkeypatch):
    row = {
        "status": "AwaitingEvidence",
        "data": dict(question="authorization", mode="live", messages=[]),
    }
    monkeypatch.setattr(routes, "access", lambda *_: row)
    monkeypatch.setattr(routes.cfg, "mode", "live")
    ctx = (None, None, None, "borrower")
    from fastapi import HTTPException
    import pytest

    def send(audio, consent=True):
        return routes.voice(
            "case", routes.Voice(language="hi-IN", audio=audio, consent=consent), ctx
        )

    valid = b64encode(b"\x1aE\xdf\xa3test").decode()
    for audio, consent, code in [
        (valid, False, 403),
        ("???", True, 422),
        ("YWJj", True, 422),
    ]:
        with pytest.raises(HTTPException) as exc:
            send(audio, consent)
        assert exc.value.status_code == code
    monkeypatch.setattr(routes, "transcribe", lambda *_: "  ")
    with pytest.raises(HTTPException) as exc:
        send(valid)
    assert exc.value.status_code == 502
    monkeypatch.setattr(routes, "transcribe", lambda *_: "हिन्दी जवाब")
    assert send(valid) == dict(text="हिन्दी जवाब")
    assert not row["data"]["messages"]
    row["data"]["busy"] = "resume"
    with pytest.raises(HTTPException) as exc:
        send(valid)
    assert exc.value.status_code == 409
