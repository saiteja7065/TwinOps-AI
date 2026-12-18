"""Create the two ignored .env files with random local passwords. Never overwrites."""

import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    backend = ROOT / "backend"
    infrastructure = ROOT / "infrastructure"
    targets = [backend / ".env", infrastructure / ".env"]
    existing = [str(path.relative_to(ROOT)) for path in targets if path.exists()]
    if existing:
        # The database volume keeps its first password, so replacing these would lock us out.
        print(f"Nothing changed. Already present: {', '.join(existing)}")
        return 1

    passwords = {
        "TWINOPS_BOOTSTRAP_DB_PASSWORD=": secrets.token_urlsafe(32),
        "TWINOPS_RUNTIME_DB_PASSWORD=": secrets.token_urlsafe(32),
    }
    passwords["TWINOPS_DB_PASSWORD="] = passwords["TWINOPS_RUNTIME_DB_PASSWORD="]

    for target in targets:
        lines = target.with_name(".env.example").read_text(encoding="utf-8").splitlines()
        filled = [line + passwords.get(line, "") for line in lines]
        target.write_text("\n".join(filled) + "\n", encoding="utf-8")
        print(f"Created {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
