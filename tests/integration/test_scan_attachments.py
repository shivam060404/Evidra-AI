from base64 import b64encode
from io import BytesIO
from shutil import which

import pytest
from conftest import drain, investigated, opened, post
from PIL import Image, ImageDraw, ImageFont

from backend.api.app.core.settings import cfg
from backend.api.app.documents import routes
from backend.packages.ai_gateway.schemas.documents import parse


def agreement_image(format):
    image = Image.new("RGB", (1100, 750), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=37)
    for i, line in enumerate(
        (
            "Loan agreement",
            "Loan: DEMO-MSME-001",
            "Date: 2026-12-01",
            "Currency: INR",
            "Months: 36",
            "Rate: 11.50%",
            "Fee: 21500.00",
        )
    ):
        draw.text((50, 50 + i * 74), line, font=font, fill="black")
    buffer = BytesIO()
    image.save(buffer, format=format)
    return buffer.getvalue()


@pytest.mark.skipif(
    not which("tesseract"), reason="Tesseract required for independent OCR"
)
@pytest.mark.parametrize("fmt,image_fmt", [("png", "PNG"), ("jpg", "JPEG")])
def test_scan_replacement(client, monkeypatch, tmp_path, fmt, image_fmt):
    path, row = opened(client)
    target = tmp_path / "DEMO-MSME-001/agreement"
    target.mkdir(parents=True)
    raw = agreement_image(image_fmt)
    (target / f"new.{fmt}").write_bytes(raw)
    monkeypatch.setattr(routes, "replacement_catalog", tmp_path)
    answer = post(
        client,
        path + "/documents/replacement",
        kind="agreement",
        version=row["version"],
        pdf=b64encode(raw).decode(),
    )
    assert answer.json()["status"] == "queued"
    drain()
    document = client.get(path).json()["data"]["docs"]["agreement"]
    assert document["status"] == "ready", document
    assert document["fields"]["fee"]["value"] == "21500.00"
    downloaded = client.get("documents/" + document["id"] + "/file")
    assert downloaded.content == raw
    assert downloaded.headers["content-type"] == (
        "image/png" if fmt == "png" else "image/jpeg"
    )
    valid = {name: field["value"] for name, field in document["fields"].items()}
    valid["rate"] += "%"
    valid["fee"] = "99999.00"  # A confident provider answer cannot override the scan.
    monkeypatch.setattr(cfg, "mode", "live")
    checked = parse(
        raw,
        "agreement",
        "DEMO-MSME-001",
        "image",
        "analyst",
        source_format=fmt,
        provider=lambda *_args, **_kwargs: {
            "usage": {
                "pages_total": 1,
                "pages_processed": 1,
                "pages_succeeded": 1,
                "pages_failed": 0,
            },
            "result": valid,
            "annotations": {
                name: {
                    "confidence": 0.98,
                    "sources": [{"filename": "source." + fmt, "page_num": 1}],
                }
                for name in valid
            },
        },
    )
    assert checked["status"] == "review" and checked["fields"]["fee"]["value"] is None


def test_reported_attachment_is_private_and_does_not_change_reconciliation(
    client, monkeypatch, tmp_path
):
    path, row = investigated(client)
    folder = tmp_path / "DEMO-MSME-001/attachments"
    folder.mkdir(parents=True)
    raw = agreement_image("PNG")
    (folder / "sample.png").write_bytes(raw)
    monkeypatch.setattr(routes, "replacement_catalog", tmp_path)
    client.headers["x-role"] = "borrower"
    reply = "investigations/" + row["data"]["run"] + "/clarifications"
    payload = {
        "case": row["id"],
        "text": "I have a synthetic agreement.",
        "language": "en-IN",
        "confirmed": True,
    }
    denied = post(client, reply, version=row["version"], attachment="AAAA", **payload)
    assert denied.json()["status"] == "quarantined"
    pending = client.get(path).json()
    assert pending["data"]["question"] and not pending["data"]["messages"]
    sent = post(
        client,
        reply,
        version=pending["version"],
        attachment=b64encode(raw).decode(),
        **payload,
    )
    assert sent.status_code == 202
    drain()
    saved = client.get(path).json()["data"]["messages"][0]
    assert "attachment" not in saved and saved["origin"] == "reported"
    download = "documents/" + saved["attachment_id"] + "/file"
    assert client.get(download).content == raw
    client.headers["x-role"] = "analyst"
    assert client.get(path).json()["data"]["result"] == row["data"]["result"]
    client.headers["x-bank"] = "Nila Bank"
    assert client.get(download).status_code == 404
