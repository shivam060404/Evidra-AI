import json
from hashlib import sha256
from pathlib import Path

from sqlalchemy import text

source = Path("knowledge/regulations/rbi.json")
registry = source.with_name("versions.json")


def lookup(locator, query="", conn=None):
    try:
        raw = source.read_bytes()
        pack = json.loads(raw)
        registered = json.loads(registry.read_text()).get(pack["version"])
        digest = sha256(raw).hexdigest()
        passage = pack["clauses"].get(locator)
        if (
            pack["issuer"] != "RBI"
            or pack["url"]
            != "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13140"
            or not registered
            or registered["sha256"] != digest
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
                {"p": passage, "q": query},
            ):
                return None
        elif query.lower() not in passage.lower():
            return None
    return {
        "id": locator,
        "summary": passage,
        "url": pack["url"],
        "version": pack["version"],
        "source_digest": digest,
        "review_status": registered["review_status"],
    }
