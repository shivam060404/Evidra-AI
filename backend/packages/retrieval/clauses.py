import json
from pathlib import Path

from sqlalchemy import text

source = Path("knowledge/regulations/rbi.json")


def lookup(locator, query="", conn=None):
    try:
        pack = json.loads(source.read_text())
        passage = pack["clauses"].get(locator)
        if (
            pack["issuer"] != "RBI"
            or pack["url"]
            != "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13140"
            or pack["version"] != "2026-10-01"
            or not isinstance(passage, str)
            or not passage.strip()
        ):
            return None
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None
    if query:
        if conn is not None and conn.dialect.name == "postgresql":
            if not conn.scalar(
                text(
                    "SELECT to_tsvector('english',:p) @@ plainto_tsquery('english',:q)"
                ),
                dict(p=passage, q=query),
            ):
                return None
        elif query.lower() not in passage.lower():
            return None
    return dict(id=locator, summary=passage, url=pack["url"], version=pack["version"])
