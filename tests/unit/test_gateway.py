from backend.packages.ai_gateway.sarvam import client


def test_wire(monkeypatch):
    calls = []

    def send(path, *args, **kwargs):
        calls.append((path, kwargs))
        return {
            "/speech-to-text": {"transcript": "नहीं"},
            "/text-to-speech": {"audios": ["wav"]},
            "/doc-ai/v1/job/extract": {"job_id": "synthetic"},
            "/doc-ai/v1/job/synthetic/status": {"status": "completed"},
            "/doc-ai/v1/job/synthetic/results": {"result": {"fee": "10000"}},
        }[path]

    monkeypatch.setattr(client, "call", send)
    assert client.transcribe(b"fixture", "hi-IN") == "नहीं"
    assert client.speak("नहीं", "hi-IN") == "wav"
    assert calls[-1][1]["json"]["language_code"] == "hi-IN"
    assert client.extract(b"fixture", ["fee"])["result"]["fee"] == "10000"


def test_reject_unregistered_function(monkeypatch):
    import pytest

    def send(path, **kwargs):
        assert kwargs["json"]["tools"][0]["function"]["name"] == "inspect"
        return {
            "choices": [
                {
                    "message": {
                        "tool_calls": [
                            {"function": {"name": "refund", "arguments": "{}"}}
                        ]
                    }
                }
            ]
        }

    monkeypatch.setattr(client, "call", send)
    with pytest.raises(ValueError, match="Unauthorized tool"):
        client.hypothesize({})


def test_inspection_schema_is_scoped_to_current_evidence(monkeypatch):
    import json

    context = {
        "options": ["missing disclosure"],
        "ids": ["source.fee"],
        "steps": ["authorization"],
    }
    payload = {
        "hypotheses": context["options"],
        "evidence": context["ids"],
        "next": "authorization",
    }

    def send(path, **kwargs):
        request = kwargs["json"]
        properties = request["tools"][0]["function"]["parameters"]["properties"]
        assert properties["hypotheses"]["items"]["enum"] == context["options"]
        assert properties["evidence"]["items"]["enum"] == context["ids"]
        assert properties["next"]["enum"] == context["steps"]
        assert request["tool_choice"] == {
            "type": "function",
            "function": {"name": "inspect"},
        }
        assert kwargs["request_timeout"] == 60
        return {
            "choices": [
                {
                    "message": {
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "inspect",
                                    "arguments": json.dumps(payload),
                                }
                            }
                        ]
                    }
                }
            ]
        }

    monkeypatch.setattr(client, "call", send)
    assert client.hypothesize(context)[0] == payload


def test_daily_limit_counts_retries_and_blocks_network(client, monkeypatch):
    import httpx
    import pytest
    from pydantic import SecretStr

    from backend.api.app.core.budget import ProviderBudgetExhausted
    from backend.packages.ai_gateway.sarvam import client as gateway

    monkeypatch.setattr(gateway.cfg, "mode", "live")
    monkeypatch.setattr(gateway.cfg, "sarvam_key", SecretStr("test"))
    monkeypatch.setattr(gateway.cfg, "live_requests_per_day", 2)
    monkeypatch.setattr(gateway.time, "sleep", lambda _: None)
    attempts = []

    def limited(method, url, **kwargs):
        attempts.append(method)
        return httpx.Response(429, request=httpx.Request(method, url))

    monkeypatch.setattr(gateway.pool, "request", limited)
    for route in ["/speech-to-text", "/v2/chat/completions"]:
        with pytest.raises(ProviderBudgetExhausted):
            gateway.call(route)
    assert attempts == ["POST", "POST"]


def test_transcription_multipart_media_types(monkeypatch):
    calls = []

    def send(path, **kwargs):
        calls.append(kwargs["files"]["file"])
        return {"transcript": "synthetic"}

    monkeypatch.setattr(client, "call", send)
    for container in ("mp4", "ogg"):
        assert client.transcribe(b"sample", "en-IN", container) == "synthetic"
    assert calls == [
        ("recording.mp4", b"sample", "audio/mp4"),
        ("recording.ogg", b"sample", "audio/ogg"),
    ]
