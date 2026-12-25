import json

import pytest
from pypdf import PdfReader

from backend.api.app.core.settings import Settings
from datasets.generate import root, titles


def test_fixtures():
    for label in (root.parent / "evaluation").glob("*.json"):
        expected = json.loads(label.read_text())
        for kind in titles:
            pages = PdfReader(root / label.stem / f"{kind}.pdf").pages
            assert len(pages) == 1
            for field in expected["fields"][kind].values():
                assert field["text"] in pages[0].extract_text().splitlines()


def test_guard():
    with pytest.raises(ValueError):
        Settings(connector="production")
    with pytest.raises(ValueError):
        Settings(mode="live", sarvam_key="")
