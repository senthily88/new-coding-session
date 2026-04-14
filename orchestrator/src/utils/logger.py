"""
Structured logger — console (rich) + file output.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from datetime import datetime

from rich.console import Console
from rich.logging import RichHandler

from .config import load_config

_cfg = load_config()

# Ensure log dir
log_dir = Path(_cfg["log_dir"])
log_dir.mkdir(parents=True, exist_ok=True)

# Console handler via rich
console = Console(stderr=True)
rich_handler = RichHandler(
    console=console,
    rich_tracebacks=True,
    show_time=True,
    show_path=False,
)

# File handler
file_handler = logging.FileHandler(
    log_dir / f"orchestrator-{datetime.now():%Y-%m-%d}.log",
    encoding="utf-8",
)
file_handler.setFormatter(
    logging.Formatter("%(asctime)s [%(levelname)s] [%(name)s] %(message)s")
)

# Root config
logging.basicConfig(
    level=getattr(logging, _cfg["log_level"].upper(), logging.INFO),
    handlers=[rich_handler, file_handler] if _cfg["enable_file_logging"] else [rich_handler],
)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger (e.g. 'RCA-Agent', 'Orchestrator')."""
    return logging.getLogger(name)
