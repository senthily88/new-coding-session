"""
Configuration loader — reads .env, provides typed access, persists state back.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(ENV_PATH, override=True)


def _env(key: str, default: str = "") -> str:
    return os.getenv(key, default)


def _env_int(key: str, default: int = 0) -> int:
    v = os.getenv(key)
    return int(v) if v not in (None, "") else default


def _env_float(key: str, default: float = 0.0) -> float:
    v = os.getenv(key)
    return float(v) if v not in (None, "") else default


def _env_bool(key: str, default: bool = False) -> bool:
    v = os.getenv(key, "")
    if v == "":
        return default
    return v.lower() in ("true", "1", "yes")


def _env_list(key: str, default: list | None = None) -> list[str]:
    v = os.getenv(key, "")
    if not v:
        return default or []
    return [s.strip() for s in v.split(",") if s.strip()]


def persist_env(updates: dict[str, str | int]) -> None:
    """Write key=value pairs back into .env file (in-place) and update os.environ."""
    content = ENV_PATH.read_text()
    for key, value in updates.items():
        pattern = re.compile(rf"^{re.escape(key)}=.*$", re.MULTILINE)
        replacement = f"{key}={value}"
        if pattern.search(content):
            content = pattern.sub(replacement, content)
        else:
            content += f"\n{replacement}"
        os.environ[key] = str(value)
    ENV_PATH.write_text(content)


# ---------------------------------------------------------------------------
# Structured config dict — imported everywhere
# ---------------------------------------------------------------------------

def load_config() -> dict:
    """Return full config dict. Call after .env is loaded/reloaded."""
    return {
        # Sprint
        "sprint_size": _env_int("SPRINT_SIZE", 50),
        "current_sprint": _env_int("CURRENT_SPRINT", 1),
        "total_sprints": _env_int("TOTAL_SPRINTS", 0),
        "max_review_iterations": _env_int("MAX_REVIEW_ITERATIONS", 5),

        # File discovery
        "target_file_patterns": _env_list("TARGET_FILE_PATTERNS", ["src/**/*.py"]),
        "exclude_patterns": _env_list("EXCLUDE_PATTERNS", ["node_modules/**"]),
        "target_base_dir": _env("TARGET_BASE_DIR", "../"),

        # State
        "orchestrator_status": _env("ORCHESTRATOR_STATUS", "idle"),
        "last_completed_sprint": _env_int("LAST_COMPLETED_SPRINT", 0),
        "last_processed_file": _env("LAST_PROCESSED_FILE", ""),

        # RCA Agent
        "rca": {
            "provider": _env("RCA_AGENT_PROVIDER", "openai"),
            "model": _env("RCA_AGENT_MODEL", "gpt-4o"),
            "base_url": _env("RCA_AGENT_BASE_URL", "https://api.openai.com/v1"),
            "api_key": _env("RCA_AGENT_API_KEY", ""),
            "temperature": _env_float("RCA_AGENT_TEMPERATURE", 0.3),
            "max_tokens": _env_int("RCA_AGENT_MAX_TOKENS", 4096),
        },

        # Implementation Agent
        "impl": {
            "provider": _env("IMPL_AGENT_PROVIDER", "anthropic"),
            "model": _env("IMPL_AGENT_MODEL", "claude-sonnet-4-20250514"),
            "base_url": _env("IMPL_AGENT_BASE_URL", "https://api.anthropic.com"),
            "api_key": _env("IMPL_AGENT_API_KEY", ""),
            "temperature": _env_float("IMPL_AGENT_TEMPERATURE", 0.2),
            "max_tokens": _env_int("IMPL_AGENT_MAX_TOKENS", 8192),
        },

        # Code Review Agent
        "review": {
            "provider": _env("REVIEW_AGENT_PROVIDER", "openai"),
            "model": _env("REVIEW_AGENT_MODEL", "gpt-4o"),
            "base_url": _env("REVIEW_AGENT_BASE_URL", "https://api.openai.com/v1"),
            "api_key": _env("REVIEW_AGENT_API_KEY", ""),
            "temperature": _env_float("REVIEW_AGENT_TEMPERATURE", 0.1),
            "max_tokens": _env_int("REVIEW_AGENT_MAX_TOKENS", 4096),
        },

        # Logging
        "log_level": _env("LOG_LEVEL", "INFO"),
        "log_dir": _env("LOG_DIR", "./logs"),
        "enable_file_logging": _env_bool("ENABLE_FILE_LOGGING", True),

        # Output
        "output_dir": _env("OUTPUT_DIR", "./output"),
        "remediation_dir": _env("REMEDIATION_DIR", "./output/remediations"),
        "reports_dir": _env("REPORTS_DIR", "./output/reports"),
    }
