"""Process-wide structured logging configuration."""

import os
import tempfile
from pathlib import Path

import structlog


def default_log_path(filename: str) -> Path:
    """The default readout path for one manual-verification entry point.

    ``ROBOT_CLEANER_LOG_DIR`` names the directory. Otherwise the readout goes
    under ``robot-cleaner-logs/`` in the system temporary directory: a readout
    is a development aid rather than a stored result, and a simulation can emit
    it faster than a working checkout should absorb.
    """
    temporary_directory = Path(tempfile.gettempdir()) / "robot-cleaner-logs"
    directory = Path(os.environ.get("ROBOT_CLEANER_LOG_DIR", temporary_directory))
    return directory / filename


def configure_logging(path: Path) -> None:
    """Configure append-only JSONL application logs using structlog's native sink."""
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = path.open("a", encoding="utf-8")
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.WriteLoggerFactory(file=stream),
        cache_logger_on_first_use=False,
    )
