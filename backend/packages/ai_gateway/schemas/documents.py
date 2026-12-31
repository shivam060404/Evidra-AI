import io
import re
import time
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field
from pypdf import PdfReader

from backend.api.app.core.settings import cfg
from backend.packages.ai_gateway.sarvam.client import extract
from datasets.generate import titles


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid")
    loan: str
    date: str
    currency: str


class Terms(Base):
    rate: str
    months: str


class Sanction(Terms):
    principal: str
    basis: str


class KFS(Terms):
    fee: str


class Agreement(Terms):
    fee: str


class Insurance(Base):
    premium: str


class Statement(Base):
    credit: str
    fee: str
    premium: str
    transaction: str


class Schedule(Base):
    instalments: str


models = {
    "sanction": Sanction,
    "kfs": KFS,
    "agreement": Agreement,
    "insurance": Insurance,
    "statement": Statement,
    "schedule": Schedule,
}


V2_HEADER = "EVIDRA SYNTHETIC / 2"
EXTRA = {"kfs": "disclosure", "agreement": "amendment", "schedule": "frequency"}


def normalize(k, v):
    if k == "disclosure":
        return "NONE" if v == "NONE" else normalize("premium", v)
    if k == "frequency" and v not in {"Monthly", "Quarterly", "Weekly"}:
        raise ValueError("Unknown repayment frequency")
    if k == "amendment" and not re.fullmatch(r"NONE|AMD-[0-9]{1,12}", v):
        raise ValueError("Invalid amendment reference")
    if k in ("principal", "credit", "premium", "fee", "rate"):
        if k == "rate":
            if not v.endswith("%"):
                raise ValueError()
            v = v[:-1]
        if not re.fullmatch(r"(?:\d{1,12}|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d{1,2})?", v):
            raise ValueError()
        digits = v.replace(",", "")
        if len(digits.split(".")[0]) > 12:
            raise ValueError("Amount exceeds the supported precision")
        return format(Decimal(digits), ".2f")
    if k == "date":
        return date.fromisoformat(v).isoformat()
    if k in ("months", "instalments") and not re.fullmatch("[1-9][0-9]{0,2}", v):
        raise ValueError()
    if not v:
        raise ValueError()
    return v


class Source(BaseModel):
    model_config = ConfigDict(strict=True)
    filename: str
    page_num: int


class Annotation(BaseModel):
    model_config = ConfigDict(strict=True)
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)
    sources: list[Source] = Field(min_length=1)


class PageUsage(BaseModel):
    model_config = ConfigDict(strict=True)
    pages_total: int
    pages_processed: int
    pages_succeeded: int
    pages_failed: int


def check_usage(res):
    usage = PageUsage.model_validate(res.get("usage"))
    if (
        usage.pages_total,
        usage.pages_processed,
        usage.pages_succeeded,
        usage.pages_failed,
    ) != (1, 1, 1, 0):
        raise ValueError("Incomplete page processing")
    return usage.model_dump()


def read_source(pdf, kind):
    if len(pdf) > 2_000_000 or not pdf.startswith(b"%PDF"):
        raise ValueError()
    pages = PdfReader(io.BytesIO(pdf)).pages
    if len(pages) != 1:
        raise ValueError()
    lines = pages[0].extract_text().splitlines()
    return read_lines(lines, kind)


def read_lines(lines, kind):
    if any(line.startswith("EVIDRA SYNTHETIC") for line in lines):
        if (
            not cfg.v2_layout
            or lines[:2] != [V2_HEADER, titles[kind]]
            or lines[-1] != "END RECORD"
        ):
            return None
        keys = list(models[kind].model_fields)
        if kind in EXTRA:
            keys.append(EXTRA[kind])
        labels = {key.title(): key for key in keys}
        values = {}
        for line in lines[2:-1]:
            label, sep, value = line.partition(" = ")
            if not sep or label not in labels or labels[label] in values:
                return None
            values[labels[label]] = value
        return {key: values.get(key, "") for key in keys}, lines
    if titles[kind] not in lines:
        return None
    model = models[kind]
    raw = {}
    for line in lines:
        label, separator, value = line.partition(": ")
        if separator and label in {name.title() for name in model.model_fields}:
            if label in raw:
                return None
            raw[label] = value
    raw = model.model_validate(
        {k: raw.get(k.title(), "") for k in model.model_fields}
    ).model_dump()
    return raw, lines


def parse(pdf, kind, loan, docid, actor, *, provider=None, source_format="pdf"):
    started = time.monotonic()
    if source_format == "pdf":
        source = read_source(pdf, kind)
    else:
        from .intake import image_text

        source = read_lines(image_text(pdf, source_format), kind)
    if source is None:
        return {"status": "review", "fields": {}}
    raw, lines = source
    layout = 2 if lines[0] == V2_HEADER else 1
    live = cfg.mode == "live"
    usage = {}
    if live:
        res = (provider or extract)(pdf, raw.keys(), operation=docid)
        if not isinstance(res, dict):
            raise ValueError("Missing extraction")
        usage = check_usage(res)
    fields = {}
    for k, v in raw.items():
        line = k.title() + (" = " if layout == 2 else ": ") + v
        confidence = None
        try:
            val = normalize(k, v)
            local = "readable"
        except ValueError:
            val = None
            local = "unreadable" if line in lines else "unknown"
        provider_state = "not_requested"
        if live:
            try:
                annotation = Annotation.model_validate(res["annotations"][k])
                result = res["result"][k]
                if (
                    not isinstance(result, str)
                    or annotation.confidence <= 0
                    or any(
                        s.page_num != 1 or s.filename != f"source.{source_format}"
                        for s in annotation.sources
                    )
                ):
                    raise ValueError("Unsupported citation")
                candidate = normalize(k, result)
                if val is None:
                    provider_state = "uncorroborated"
                elif candidate != val:
                    provider_state = "contradictory"
                    val = None
                else:
                    provider_state = "matched"
                    confidence = annotation.confidence
            except (ValueError, KeyError, TypeError):
                provider_state = "unverified"
                val = None
        fields[k] = {
            "id": docid + "." + k,
            "local": local,
            "provider": provider_state,
            "page": 1,
            "version": 1,
            "fact_revision": 1,
            "text": line if line in lines else None,
            "value": val,
            "actor": actor,
            "origin": "extracted",
            "confidence": confidence,
        }
    ok = (
        raw["loan"] == loan
        and raw["currency"] == "INR"
        and all(f["value"] is not None for f in fields.values())
    )
    return {
        "status": "ready" if ok else "review",
        "format_version": layout,
        "local_method": "pdf_text" if source_format == "pdf" else "tesseract",
        "fields": fields,
        "usage": usage,
        "mode": cfg.mode,
        "elapsed_ms": round((time.monotonic() - started) * 1000),
    }
