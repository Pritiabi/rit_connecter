"""Application-wide logging setup (Phase 10).

Nothing before this phase configured Python's `logging` module at all, so
every unhandled error was invisible outside of uvicorn's own access log.
This gives every module a consistent, leveled logger via `logging.getLogger(__name__)`
without changing any request/response behavior.
"""
import logging
import sys

from app.core.config import settings


def configure_logging() -> None:
    level = logging.DEBUG if settings.DEBUG else logging.INFO
    root = logging.getLogger()
    if root.handlers:
        # Already configured (e.g. re-imported under a test runner) — avoid
        # attaching duplicate handlers that would double-log every line.
        root.setLevel(level)
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(fmt="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    )
    root.addHandler(handler)
    root.setLevel(level)

    # uvicorn's own loggers already format nicely — just align their level.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).setLevel(level)
