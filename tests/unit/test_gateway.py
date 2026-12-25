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

    context = dict(
        options=["missing disclosure"], ids=["source.fee"], steps=["authorization"]
    )
    payload = dict(
        hypotheses=context["options"], evidence=context["ids"], next="authorization"
    )

    def send(path, **kwargs):
        request = kwargs["json"]
        properties = request["tools"][0]["function"]["parameters"]["properties"]
        assert properties["hypotheses"]["items"]["enum"] == context["options"]
        assert properties["evidence"]["items"]["enum"] == context["ids"]
        assert properties["next"]["enum"] == context["steps"]
        assert request["tool_choice"] == dict(
            type="function", function=dict(name="inspect")
        )
        assert kwargs["request_timeout"] == 60
        return dict(
            choices=[
                dict(
                    message=dict(
                        tool_calls=[
                            dict(
                                function=dict(
                                    name="inspect", arguments=json.dumps(payload)
                                )
                            )
                        ]
                    )
                )
            ]
        )

    monkeypatch.setattr(client, "call", send)
    assert client.hypothesize(context)[0] == payload
