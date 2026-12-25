from base64 import b64decode
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import Field, StrictBool

from backend.packages.ai_gateway.sarvam.client import speak, transcribe

from ..core.http import Body, access, api, auth
from ..core.settings import cfg


class Voice(Body):
    language: Literal["hi-IN", "en-IN"]
    consent: StrictBool
    audio: str = Field(default="", max_length=1500000)


@api.post("/cases/{cid}/voice")
def voice(cid: str, body: Voice, ctx=Depends(auth)):
    row = access(ctx, cid)
    d = row["data"]
    if not body.consent or ctx[3] != "borrower" or not d.get("question"):
        raise HTTPException(403)
    if row["status"] != "AwaitingEvidence" or d.get("busy") or d["messages"]:
        raise HTTPException(409, "Question already answered")
    if cfg.mode != "live" or d.get("mode", "replay") != "live":
        raise HTTPException(503, "Replay supports typed replies")
    if body.audio:
        try:
            raw = b64decode(body.audio, validate=True)
            if not raw.startswith(b"\x1aE\xdf\xa3"):
                raise ValueError()
        except ValueError:
            raise HTTPException(422, "Expected a WebM recording") from None
    try:
        if body.audio:
            draft = transcribe(raw, body.language).strip()
            if not 2 <= len(draft) <= 500:
                raise ValueError()
            return dict(text=draft)
        audio = speak(d["explanation"][body.language], body.language)
        wav = b64decode(audio, validate=True)
        if wav[:4] != b"RIFF" or wav[8:12] != b"WAVE" or len(wav) <= 44:
            raise ValueError()
        return dict(audio=audio)
    except Exception:
        raise HTTPException(502, "Speech unavailable. Use typed reply.") from None
