"""Logging: console + per-run file handler, one format everywhere."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from .paths import LOGS, ensure_dir

_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
_DATEFMT = "%Y-%m-%dT%H:%M:%S"


def get_logger(name: str = "p1", logfile: Path = None, level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False
    if logger.handlers:
        # Re-configuring an existing logger would duplicate lines; keep as-is unless a
        # new file handler is explicitly requested and not yet attached.
        if logfile is None:
            return logger
        target = str(Path(logfile).resolve())
        if any(isinstance(h, logging.FileHandler) and h.baseFilename == target for h in logger.handlers):
            return logger
    else:
        stream = logging.StreamHandler(stream=sys.stdout)
        stream.setFormatter(logging.Formatter(_FORMAT, datefmt=_DATEFMT))
        logger.addHandler(stream)
    if logfile is not None:
        logfile = Path(logfile)
        ensure_dir(logfile.parent)
        fh = logging.FileHandler(logfile, encoding="utf-8")
        fh.setFormatter(logging.Formatter(_FORMAT, datefmt=_DATEFMT))
        logger.addHandler(fh)
    return logger


def default_logfile(name: str) -> Path:
    return LOGS / f"{name}.log"
