"""Bounded intake for operator-approved synthetic documents."""

import os
import subprocess
from base64 import b64decode
from io import BytesIO
from urllib.parse import urlsplit

from PIL import Image

from backend.api.app.core.settings import cfg

MAX_BYTES = 1_050_000
MAX_PIXELS = 6_000_000
MEDIA_TYPES = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg"}


FORMATS = {
    "pdf": (b"%PDF-", {".pdf"}),
    "png": (b"\x89PNG\r\n\x1a\n", {".png"}),
    "jpg": (b"\xff\xd8\xff", {".jpg", ".jpeg"}),
}


def catalog_files(folder):
    """Only regular files under a trusted loan and purpose directory are eligible."""
    try:
        if any(
            path.is_symlink() for path in (folder, folder.parent, folder.parent.parent)
        ):
            return
        if not folder.is_dir():
            return
        if (
            urlsplit(cfg.origin).hostname not in {"localhost", "127.0.0.1"}
            and not os.statvfs(folder).f_flag & os.ST_RDONLY
        ):
            return
        for path in folder.iterdir():
            if (
                path.is_symlink()
                or not path.is_file()
                or not 0 < path.stat().st_size <= MAX_BYTES
            ):
                continue
            for kind, (magic, extensions) in FORMATS.items():
                if path.suffix.lower() in extensions:
                    with path.open("rb") as stream:
                        if stream.read(len(magic)) == magic:
                            yield path, kind
                    break
    except OSError:
        return


def available(folder):
    return next(catalog_files(folder), None) is not None


def approved_bytes(encoded, folder):
    try:
        raw = b64decode(encoded, validate=True)
    except ValueError:
        return b"", None
    if not 0 < len(raw) <= MAX_BYTES:
        return raw, None
    try:
        for path, kind in catalog_files(folder):
            if path.stat().st_size == len(raw) and path.read_bytes() == raw:
                return raw, kind
    except OSError:
        return raw, None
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
