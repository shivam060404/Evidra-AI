"""Initialize only missing local Compose passwords. Preserve provider settings."""

import os
import re
import secrets
import tempfile
from pathlib import Path

PASSWORDS = ("POSTGRES_PASSWORD", "APP_PASSWORD", "WORKER_PASSWORD", "S3_PASSWORD")


def configure(directory: Path):
    target = directory / ".env"
    if target.is_symlink():
        raise ValueError("Refusing to modify a linked environment file")
    source = target if target.exists() else directory / ".env.example"
    original = source.read_text()
    updated = original
    for name in PASSWORDS:
        pattern = rf"^{name}=[ \t]*$"
        if re.search(pattern, updated, re.MULTILINE):
            updated = re.sub(
                pattern, name + "=" + secrets.token_hex(24), updated, flags=re.MULTILINE
            )
        elif not re.search(rf"^\s*(?:export\s+)?{name}\s*=", updated, re.MULTILINE):
            updated = updated.rstrip("\n") + f"\n{name}={secrets.token_hex(24)}\n"
    if target.exists() and original == updated:
        return
    with tempfile.NamedTemporaryFile(
        "w", dir=directory, prefix=".env.", delete=False
    ) as temp:
        temp.write(updated)
    os.replace(temp.name, target)


if __name__ == "__main__":
    configure(Path.cwd())
