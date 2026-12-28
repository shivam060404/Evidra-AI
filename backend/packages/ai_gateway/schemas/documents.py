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


models = dict(
    sanction=Sanction,
    kfs=KFS,
    agreement=Agreement,
    insurance=Insurance,
    statement=Statement,
    schedule=Schedule,
)


def normalize(k, v):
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
        return dict(status="review", fields={})
    raw, lines = source
    live = cfg.mode == "live"
    usage = {}
    if live:
        res = (provider or extract)(
            pdf, models[kind].model_fields.keys(), operation=docid
        )
        if not isinstance(res, dict):
            raise ValueError("Missing extraction")
        usage = check_usage(res)
    fields = {}
    for k, v in raw.items():
        line = f"{k.title()}: {v}"
        confidence = None
        try:
            val = normalize(k, v)
            if live:
                annotation = Annotation.model_validate(res["annotations"][k])
                result = res["result"][k]
                if (
                    not isinstance(result, str)
                    or normalize(k, result) != val
                    or annotation.confidence <= 0
                    or any(
                        s.page_num != 1 or s.filename != f"source.{source_format}"
                        for s in annotation.sources
                    )
                ):
                    raise ValueError("Unsupported citation")
                confidence = annotation.confidence
        except (ValueError, KeyError, TypeError):
            val = None
        fields[k] = dict(
            id=docid + "." + k,
            page=1,
            version=1,
            text=line if line in lines else None,
            value=val,
            actor=actor,
            origin="extracted",
            confidence=confidence,
        )
    ok = (
        raw["loan"] == loan
        and raw["currency"] == "INR"
        and all(f["value"] is not None for f in fields.values())
    )
    return dict(
        status="ready" if ok else "review",
        fields=fields,
        usage=usage,
        mode=cfg.mode,
        elapsed_ms=round((time.monotonic() - started) * 1000),
    )
