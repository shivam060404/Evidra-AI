"""Per-client guard and shared burst ceilings for POST traffic."""

from collections import OrderedDict
from time import monotonic, time

from sqlalchemy import and_, case, or_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .db import engine, http_windows

from .http import digest

windows = OrderedDict()


def category(path):
    return (
        "session"
        if path.endswith(
            ("/session", "/session/login", "/session/login/account", "/session/logout")
        )
        else "voice"
        if path.endswith("/voice")
        else "command"
    )


def allowed(request):
    if request.method != "POST":
        return True
    group = category(request.url.path)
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


SHARED_CEILINGS = {"session": 90, "voice": 60, "command": 300}


def shared_allowed(group):
    """Use one database row per category even across API replicas."""
    limit = SHARED_CEILINGS[group]
    window = int(time()) // 60
    with engine.begin() as c:
        insert = pg_insert if c.dialect.name == "postgresql" else sqlite_insert
        values = http_windows.c
        stmt = (
            insert(http_windows)
            .values(category=group, window=window, requests=1)
            .on_conflict_do_update(
                index_elements=[values.category],
                set_={
                    "window": window,
                    "requests": case(
                        (values.window < window, 1), else_=values.requests + 1
                    ),
                },
                where=or_(
                    values.window < window,
                    and_(values.window == window, values.requests < limit),
                ),
            )
            .returning(values.requests)
        )
        return c.scalar(stmt) is not None
