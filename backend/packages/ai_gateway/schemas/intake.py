"""Bounded intake for operator-approved synthetic documents."""

from base64 import b64decode
from io import BytesIO
import subprocess

from PIL import Image

MAX_BYTES = 1_050_000
MAX_PIXELS = 6_000_000
MEDIA_TYPES = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg"}


def approved_bytes(encoded, folder):
    try:
        raw = b64decode(encoded, validate=True)
    except ValueError:
        return b"", None
    if len(raw) > MAX_BYTES:
        return raw, None
    kind = next(
        (
            kind
            for marker, kind in (
                (b"%PDF-", "pdf"),
                (b"\x89PNG\r\n\x1a\n", "png"),
                (b"\xff\xd8\xff", "jpg"),
            )
            if raw.startswith(marker)
        ),
        None,
    )
    if not kind:
        return raw, None
    extensions = {"pdf": {".pdf"}, "png": {".png"}, "jpg": {".jpg", ".jpeg"}}
    if folder.is_dir() and any(
        path.is_file()
        and path.suffix.lower() in extensions[kind]
        and path.stat().st_size == len(raw)
        and path.read_bytes() == raw
        for path in folder.iterdir()
    ):
        return raw, kind
    return raw, None


def image_text(raw, kind):
    with Image.open(
        BytesIO(raw), formats=["PNG" if kind == "png" else "JPEG"]
    ) as image:
        if (
            image.width * image.height > MAX_PIXELS
            or getattr(image, "n_frames", 1) != 1
        ):
            raise ValueError("Unsupported image dimensions or frame count")
        image.verify()
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6"],
        input=raw,
        capture_output=True,
        timeout=12,
        check=True,
        env={
            "PATH": "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin",
            "OMP_THREAD_LIMIT": "1",
        },
    )
    return result.stdout.decode("utf-8").splitlines()
