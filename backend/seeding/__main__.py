"""The only way to load the dataset: python -m seeding. The API never runs this."""

import argparse
import sys
import time
from datetime import UTC, datetime

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.db import Database
from app.errors import ApiError
from seeding.dataset import DATASET_SHA256, GENERATOR_VERSION, build, dataset_sha256
from seeding.loader import SeedRefused, check, load
from seeding.settings import SeedSettings


def run(settings: SeedSettings, check_only: bool) -> None:
    database = Database(settings, program="twinops-seed", read_only=False)
    try:
        if check_only:
            check(database)
            print("The database is safe to load. Nothing was changed.")
            return
        started, clock = datetime.now(UTC), time.perf_counter()
        organizations = build()
        if dataset_sha256(organizations) != DATASET_SHA256:
            raise SeedRefused("This computer generated different content than the recorded hash")
        built, generated = datetime.now(UTC), time.perf_counter()
        results = load(database, organizations, (started, built))
        loaded = time.perf_counter()
    finally:
        database.dispose()

    print(f"{GENERATOR_VERSION}, SHA-256 {DATASET_SHA256}")
    for result in results:
        action = "Loaded" if result.inserted else "Already present and identical"
        print(f"{action}: {result.organization.name}, ID {result.organization.id}")
        print("  " + ", ".join(f"{name} {count}" for name, count in result.counts.items()))
    print(f"Generated in {generated - clock:.2f} s, database work {loaded - generated:.2f} s")


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m seeding", description=__doc__)
    parser.add_argument("--check", action="store_true", help="check the database and load nothing")
    options = parser.parse_args(arguments)
    try:
        run(SeedSettings(), options.check)
    except ValidationError as error:
        fields = ", ".join(sorted({".".join(map(str, e["loc"])) for e in error.errors()}))
        print(f"Invalid settings in backend/.env.seed: {fields}", file=sys.stderr)
    except SeedRefused as error:
        print(f"No row was added or changed. {error}", file=sys.stderr)
    except ApiError as error:  # the connection arrived with an organization already set
        print(f"No row was added or changed. {error.detail}", file=sys.stderr)
    except SQLAlchemyError as error:  # its text can hold stored values, so only name it
        cause = type(getattr(error, "orig", None) or error).__name__
        print(f"No row was added or changed. PostgreSQL stopped the load: {cause}", file=sys.stderr)
    else:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
