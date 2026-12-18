"""Create the ignored local settings files, or add passwords that are missing from them.

A value that already exists is never changed: the database keeps the passwords it was given.
"""

import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INFRASTRUCTURE = "infrastructure/.env"

# Each backend password is a copy of one in infrastructure/.env.
COPIES = {
    "backend/.env": ("TWINOPS_DB_PASSWORD", "TWINOPS_RUNTIME_DB_PASSWORD"),
    "backend/.env.migration": ("TWINOPS_MIGRATION_DB_PASSWORD", "TWINOPS_MIGRATOR_DB_PASSWORD"),
    "backend/.env.seed": ("TWINOPS_SEED_DB_PASSWORD", "TWINOPS_SEED_DB_PASSWORD"),
}


def load(root: Path, name: str) -> str:
    """The existing file, or its committed template."""
    path = root / name
    source = path if path.exists() else path.with_name(f"{path.name}.example")
    return source.read_text(encoding="utf-8")


def value_of(key: str, text: str) -> str:
    match = re.search(rf"^{key}=(.+)$", text, re.MULTILINE)
    return match[1].strip() if match else ""


def with_value(key: str, value: str, text: str) -> str:
    """Set one value, unless the file already has it."""
    if value_of(key, text):
        return text
    filled, count = re.subn(rf"^{key}=[ \t]*$", f"{key}={value}", text, flags=re.MULTILINE)
    return filled if count else f"{text.rstrip()}\n{key}={value}\n"


def main(root: Path = ROOT) -> int:
    template = (root / f"{INFRASTRUCTURE}.example").read_text(encoding="utf-8")
    files = {INFRASTRUCTURE: load(root, INFRASTRUCTURE)}
    for key in re.findall(r"^(\w+_PASSWORD)=", template, re.MULTILINE):
        files[INFRASTRUCTURE] = with_value(key, secrets.token_urlsafe(32), files[INFRASTRUCTURE])

    for name, (key, source) in COPIES.items():
        password = value_of(source, files[INFRASTRUCTURE])
        files[name] = with_value(key, password, load(root, name))
        if value_of(key, files[name]) != password:
            print(f"Nothing changed. The password in {name} differs from {INFRASTRUCTURE}.")
            return 1

    for name, text in files.items():
        target = root / name
        before = target.read_text(encoding="utf-8") if target.exists() else None
        if text != before:
            target.write_text(text, encoding="utf-8", newline="\n")
        state = "Created" if before is None else "Unchanged" if text == before else "Updated"
        print(f"{state} {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
