from __future__ import annotations

import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

LOGGER_NAME = "course_workbench"
_ALLOWED_FIELDS = {
    "platform",
    "resource",
    "status",
    "error_code",
    "generation",
    "count",
    "courses",
    "activities",
    "tasks",
    "missing_fields",
    "duration_ms",
}


def configure_logger(log_dir: Path) -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for old_handler in list(logger.handlers):
        logger.removeHandler(old_handler)
        old_handler.close()
    handler = RotatingFileHandler(
        log_dir / "course_workbench.log",
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger


def log_event(logger: logging.Logger, event: str, **fields: Any) -> None:
    safe = {key: value for key, value in fields.items() if key in _ALLOWED_FIELDS}
    logger.info("%s %s", event, json.dumps(safe, ensure_ascii=False, sort_keys=True))
