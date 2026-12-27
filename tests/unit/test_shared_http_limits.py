from backend.api.app.core import limits


def test_shared_limit_resets_and_separates_categories(client, monkeypatch):
    monkeypatch.setattr(limits, "SHARED_CEILINGS", {"session": 2, "voice": 1})
    monkeypatch.setattr(limits, "time", lambda: 60)
    assert limits.shared_allowed("session")
    assert limits.shared_allowed("session")
    assert not limits.shared_allowed("session")
    assert limits.shared_allowed("voice")
    assert not limits.shared_allowed("voice")
    monkeypatch.setattr(limits, "time", lambda: 120)
    assert limits.shared_allowed("session")
