import hashlib
import json
from pathlib import Path

content = Path("knowledge/policies/tools.json").read_bytes()
version = hashlib.sha256(content).hexdigest()[:16]
tools = json.loads(content)


def authorize(tool, role, state, approved=False):
    if tool not in tools:
        return "UNKNOWN_TOOL"
    allowed, states, _timeout, _risk = tools[tool]
    if role != allowed:
        return "ROLE_DENIED"
    if state not in states:
        return "STATE_DENIED"
    if tool == "dispatch" and not approved:
        return "APPROVAL_REQUIRED"
    return "ALLOW"


def installed(expected):
    try:
        return (
            version == expected[:16]
            and hashlib.sha256(content).hexdigest() == expected
            and Path("knowledge/policies/tools.json").read_bytes() == content
            and json.loads(content) == tools
        )
    except OSError:
        return False
