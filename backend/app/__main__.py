"""Start the local API with: python -m app"""

import sys

import uvicorn
from pydantic import ValidationError
from pydantic_settings import SettingsError

from app.config import Settings
from app.logs import configure_logging
from app.main import create_app


def main() -> int:
    try:
        settings = Settings()
    except ValidationError as exc:
        print("Configuration is invalid. The API did not start.", file=sys.stderr)
        for error in exc.errors(include_input=False, include_context=False, include_url=False):
            print(f"  {'.'.join(map(str, error['loc']))}: {error['msg']}", file=sys.stderr)
        return 2
    except SettingsError as exc:  # names the setting and its source, never the value
        print(f"Configuration is invalid. The API did not start.\n  {exc}", file=sys.stderr)
        return 2

    configure_logging(settings.log_level, secrets=(settings.db_password.get_secret_value(),))
    uvicorn.run(
        create_app(settings),
        host=settings.api_host,
        port=settings.api_port,
        workers=1,
        log_config=None,  # keep our JSON logging
        access_log=False,  # uvicorn's access log would print raw paths and query strings
        proxy_headers=False,
        server_header=False,
        timeout_graceful_shutdown=10,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
