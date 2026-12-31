"""Print an allowlisted run manifest from the repository root without network I/O."""

import json
import platform
import re
import shutil
import subprocess
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from alembic.script import ScriptDirectory

from backend.api.app.core.settings import cfg
from backend.api.app.core.telemetry import identity
from backend.packages.retrieval.clauses import lookup
from backend.packages.rules_engine.policy import version as policy_version


def command(*args):
    if not shutil.which(args[0]):
        return None
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else None


def manifest():
    packages = {}
    for file in ("backend/requirements.txt", "backend/requirements-dev.txt"):
        for pin in Path(file).read_text().splitlines():
            name = re.split(r"[=\[]", pin)[0]
            try:
                packages[name] = version(name)
            except PackageNotFoundError:
                packages[name] = None
    lock = Path("frontend/package-lock.json")
    frontend = json.loads(lock.read_text())["packages"]
    rule = lookup("348(1)") or {}
    status = command("git", "status", "--porcelain")
    return {
        "format": 1,
        "timestamp": datetime.now(UTC).isoformat(),
        "checkout": command("git", "rev-parse", "HEAD"),
        "dirty": bool(status) if status is not None else None,
        **identity(),
        "platform": [platform.system(), platform.machine()],
        "python": platform.python_version(),
        "node": command("node", "--version"),
        "python_packages": packages,
        "frontend_lock_sha256": sha256(lock.read_bytes()).hexdigest(),
        "frontend_locked": {
            name: frontend["node_modules/" + name]["version"]
            for section in ("dependencies", "devDependencies")
            for name in frontend[""][section]
        },
        "schema_head": ScriptDirectory("backend/api/migrations").get_current_head(),
        "database_driver": cfg.database_url.partition(":")[0],
        "rule_version": rule.get("version"),
        "rule_digest": rule.get("source_digest"),
        "policy_version": policy_version,
        "provider_mode": cfg.mode,
        "access_mode": cfg.access_mode,
        "stage_timings": cfg.stage_timings,
        "planner_mode": cfg.planner_mode,
        "fee_adjustments": cfg.fee_adjustments,
        "v2_shadow": cfg.v2_shadow,
        "v2_layout": cfg.v2_layout,
    }


if __name__ == "__main__":
    print(json.dumps(manifest(), indent=2, sort_keys=True))
