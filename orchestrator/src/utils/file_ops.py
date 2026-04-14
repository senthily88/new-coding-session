"""
File operations utility — CLI-like read / write / edit / glob for agents.
"""
from __future__ import annotations

import os
import shutil
from glob import glob as _glob
from pathlib import Path
from typing import Optional

from .logger import get_logger

log = get_logger("FileOps")


# ── Read ─────────────────────────────────────────────────────

def read_file(file_path: str | Path) -> Optional[str]:
    """Read entire file. Returns None on failure."""
    try:
        p = Path(file_path).resolve()
        content = p.read_text(encoding="utf-8", errors="replace")
        log.debug(f"Read {p} ({len(content)} chars)")
        return content
    except Exception as exc:
        log.error(f"Failed to read {file_path}: {exc}")
        return None


def read_file_lines(file_path: str | Path, start: int = 1, limit: int = 99999) -> Optional[str]:
    """Read file with line numbers (1-indexed). Good for passing context to LLMs."""
    content = read_file(file_path)
    if content is None:
        return None
    lines = content.splitlines()
    end = min(start - 1 + limit, len(lines))
    numbered = [f"{i + 1}: {lines[i]}" for i in range(start - 1, end)]
    return "\n".join(numbered)


# ── Write ────────────────────────────────────────────────────

def write_file(file_path: str | Path, content: str) -> bool:
    """Write content to file. Creates parent dirs."""
    try:
        p = Path(file_path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        log.debug(f"Wrote {p} ({len(content)} chars)")
        return True
    except Exception as exc:
        log.error(f"Failed to write {file_path}: {exc}")
        return False


def append_file(file_path: str | Path, content: str) -> bool:
    """Append content to file."""
    try:
        p = Path(file_path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(content)
        return True
    except Exception as exc:
        log.error(f"Failed to append {file_path}: {exc}")
        return False


# ── Edit ─────────────────────────────────────────────────────

def edit_file(
    file_path: str | Path,
    old_str: str,
    new_str: str,
    replace_all: bool = False,
) -> bool:
    """Find old_str in file and replace with new_str. Returns True if changed."""
    try:
        p = Path(file_path).resolve()
        content = p.read_text(encoding="utf-8")
        if old_str not in content:
            log.warning(f"Edit target not found in {file_path}")
            return False
        if replace_all:
            content = content.replace(old_str, new_str)
        else:
            content = content.replace(old_str, new_str, 1)
        p.write_text(content, encoding="utf-8")
        log.debug(f"Edited {p}")
        return True
    except Exception as exc:
        log.error(f"Failed to edit {file_path}: {exc}")
        return False


# ── Filesystem helpers ───────────────────────────────────────

def file_exists(file_path: str | Path) -> bool:
    return Path(file_path).resolve().exists()


def ensure_dir(dir_path: str | Path) -> None:
    Path(dir_path).resolve().mkdir(parents=True, exist_ok=True)


def copy_file(src: str | Path, dst: str | Path) -> bool:
    try:
        d = Path(dst).resolve()
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(Path(src).resolve()), str(d))
        return True
    except Exception as exc:
        log.error(f"Copy failed {src} -> {dst}: {exc}")
        return False


def delete_file(file_path: str | Path) -> bool:
    try:
        Path(file_path).resolve().unlink()
        return True
    except Exception as exc:
        log.error(f"Delete failed {file_path}: {exc}")
        return False


def get_file_info(file_path: str | Path) -> Optional[dict]:
    try:
        p = Path(file_path).resolve()
        stat = p.stat()
        return {
            "path": str(p),
            "size": stat.st_size,
            "ext": p.suffix,
            "modified": stat.st_mtime,
        }
    except Exception:
        return None


# ── Glob / discovery ─────────────────────────────────────────

def discover_files(
    patterns: list[str],
    exclude_patterns: list[str] | None = None,
    base_dir: str = ".",
) -> list[str]:
    """
    Discover files matching glob patterns under base_dir.
    Returns sorted list of absolute paths.
    """
    base = Path(base_dir).resolve()
    exclude = set()

    for ep in (exclude_patterns or []):
        exclude.update(str(p) for p in base.glob(ep))

    found: list[str] = []
    for pattern in patterns:
        for match in base.glob(pattern):
            abs_path = str(match.resolve())
            if match.is_file() and abs_path not in exclude and abs_path not in found:
                found.append(abs_path)

    found.sort()
    log.info(f"Discovered {len(found)} files from {len(patterns)} patterns in {base}")
    return found
