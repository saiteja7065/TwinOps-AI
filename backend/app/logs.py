"""One JSON object per log line, without secrets, raw paths or exception messages."""

import json
import logging
import re
import sys
import traceback
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

# Only these extra fields are ever written. A new field has to be added here deliberately.
FIELDS = ("route", "method", "status", "duration_ms", "code")
URL_CREDENTIALS = re.compile(r"://[^/\s@]+@")


class JsonFormatter(logging.Formatter):
    def __init__(self, secrets: tuple[str, ...] = ()) -> None:
        super().__init__()
        self._secrets = secrets

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        entry.update({name: getattr(record, name) for name in FIELDS if hasattr(record, name)})
        if record.exc_info and record.exc_info[0]:
            # Exception text can contain SQL or user input, so keep only its type and location.
            entry["error_type"] = record.exc_info[0].__name__
            entry["error_at"] = [
                f"{'/'.join(Path(frame.filename).parts[-3:])}:{frame.lineno} {frame.name}"
                for frame in traceback.extract_tb(record.exc_info[2])[-8:]
            ]
        return json.dumps({name: self._redact(value) for name, value in entry.items()})

    def _redact(self, value: object) -> object:
        if isinstance(value, list):
            return [self._redact(item) for item in value]
        if not isinstance(value, str):
            return value
        text = value
        for secret in self._secrets:
            text = text.replace(secret, "[redacted]")
        return URL_CREDENTIALS.sub("://[redacted]@", text)


def configure_logging(level: str, secrets: tuple[str, ...]) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(secrets))
    logging.basicConfig(level=level, handlers=[handler], force=True)
