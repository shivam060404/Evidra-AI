"""Single-process demo guard. Enforce fleet-wide quotas at the gateway before hosting."""

from collections import OrderedDict
from time import monotonic

from .http import digest

windows = OrderedDict()


def allowed(request):
    if request.method != "POST":
        return True
    path = request.url.path
    group = (
        "session"
        if path.endswith(("/session", "/session/login", "/session/logout"))
        else "voice"
        if path.endswith("/voice")
        else "command"
    )
    subject = (
        request.client.host
        if group == "session" and request.client
        else request.cookies.get("fs", "")
    )
    key = (group, digest(subject))
    now = monotonic()
    start, count = windows.get(key, (now, 0))
    if now - start >= 60:
        start, count = now, 0
    windows[key] = (start, count + 1)
    if len(windows) > 4096:
        windows.popitem(last=False)
    return count < {"session": 90, "voice": 10, "command": 60}[group]
