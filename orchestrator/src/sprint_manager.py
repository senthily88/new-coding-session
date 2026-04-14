"""
Sprint Manager — discovers files, batches into sprints, tracks progress, persists to .env.

LangGraph node functions:
  - init_sprints_node(state)    → discover files, compute total sprints, load batch
  - advance_file_node(state)    → move to next file in batch or signal sprint done
  - advance_sprint_node(state)  → move to next sprint or signal completion
"""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path

from .utils.config import load_config, persist_env
from .utils.file_ops import discover_files, write_file, ensure_dir
from .utils.logger import get_logger
from .state import OrchestratorState

log = get_logger("SprintManager")


# ─── Node: Initialize sprints ────────────────────────────────

def init_sprints_node(state: OrchestratorState) -> dict:
    """
    First node in the graph. Discovers files, computes sprints,
    loads the current batch. Supports --resume from .env state.
    """
    cfg = load_config()

    # Discover all target files
    all_files = discover_files(
        cfg["target_file_patterns"],
        cfg["exclude_patterns"],
        cfg["target_base_dir"],
    )

    if not all_files:
        log.warning("No files discovered — nothing to process")
        return {
            "all_files": [],
            "total_sprints": 0,
            "status": "completed",
            "messages": ["No files discovered. Orchestrator complete."],
        }

    sprint_size = cfg["sprint_size"]
    total_sprints = math.ceil(len(all_files) / sprint_size)

    # Resume support: pick up from last completed sprint
    current_sprint = cfg["current_sprint"]
    last_completed = cfg["last_completed_sprint"]
    if last_completed >= current_sprint:
        current_sprint = last_completed + 1

    if current_sprint > total_sprints:
        log.info("All sprints already completed!")
        return {
            "all_files": all_files,
            "total_sprints": total_sprints,
            "current_sprint": current_sprint,
            "status": "completed",
            "messages": [f"All {total_sprints} sprints already completed."],
        }

    # Compute current batch
    start = (current_sprint - 1) * sprint_size
    end = min(start + sprint_size, len(all_files))
    batch = all_files[start:end]

    persist_env({
        "TOTAL_SPRINTS": str(total_sprints),
        "CURRENT_SPRINT": str(current_sprint),
        "ORCHESTRATOR_STATUS": "running",
    })

    log.info(
        f"Initialized: {len(all_files)} files, {total_sprints} sprints, "
        f"starting at sprint {current_sprint} ({len(batch)} files)"
    )

    return {
        "all_files": all_files,
        "total_sprints": total_sprints,
        "current_sprint": current_sprint,
        "sprint_size": sprint_size,
        "current_batch": batch,
        "current_file_index": 0,
        "current_file_path": batch[0] if batch else "",
        "review_iteration": 1,
        "max_review_iterations": cfg["max_review_iterations"],
        "remediation_context": "",
        "status": "running",
        "sprint_analyses": [],
        "sprint_implementations": [],
        "sprint_reviews": [],
        "sprint_reports": [],
        "messages": [
            f"Sprint {current_sprint}/{total_sprints} started: "
            f"{len(batch)} files ({all_files[start]} ... {all_files[end-1]})"
        ],
    }


# ─── Node: Advance to next file in current sprint ────────────

def advance_file_node(state: OrchestratorState) -> dict:
    """Move to the next file in the batch. Reset review iteration."""
    idx = state["current_file_index"] + 1
    batch = state["current_batch"]
    sprint = state["current_sprint"]

    if idx >= len(batch):
        # Sprint complete — will be caught by the conditional edge
        log.info(f"Sprint {sprint} — all {len(batch)} files processed")
        return {
            "current_file_index": idx,
            "messages": [f"Sprint {sprint} — all files processed, generating report"],
        }

    file_path = batch[idx]
    persist_env({"LAST_PROCESSED_FILE": file_path})

    log.info(f"Sprint {sprint} — advancing to file {idx+1}/{len(batch)}: {file_path}")

    return {
        "current_file_index": idx,
        "current_file_path": file_path,
        "review_iteration": 1,
        "remediation_context": "",
        "messages": [f"Sprint {sprint} — file {idx+1}/{len(batch)}: {file_path}"],
    }


# ─── Node: Advance to next sprint ────────────────────────────

def advance_sprint_node(state: OrchestratorState) -> dict:
    """
    Finalize current sprint (write report), then load next batch.
    If all sprints done, set status=completed.
    """
    cfg = load_config()
    sprint = state["current_sprint"]
    total = state["total_sprints"]
    all_files = state["all_files"]
    sprint_size = state["sprint_size"]

    # ── Write sprint report ──
    report = _build_sprint_report(state)
    _save_sprint_report(report, cfg)

    persist_env({"LAST_COMPLETED_SPRINT": str(sprint)})
    log.info(f"Sprint {sprint}/{total} completed. Report saved.")

    # ── Check if done ──
    next_sprint = sprint + 1
    if next_sprint > total:
        persist_env({
            "ORCHESTRATOR_STATUS": "completed",
            "CURRENT_SPRINT": str(next_sprint),
        })
        log.info("🎉 ALL SPRINTS COMPLETED")
        return {
            "current_sprint": next_sprint,
            "sprint_reports": [report],
            "status": "completed",
            "messages": [f"All {total} sprints completed!"],
        }

    # ── Load next batch ──
    start = (next_sprint - 1) * sprint_size
    end = min(start + sprint_size, len(all_files))
    batch = all_files[start:end]

    persist_env({
        "CURRENT_SPRINT": str(next_sprint),
        "ORCHESTRATOR_STATUS": "running",
    })

    log.info(f"Starting Sprint {next_sprint}/{total}: {len(batch)} files")

    return {
        "current_sprint": next_sprint,
        "current_batch": batch,
        "current_file_index": 0,
        "current_file_path": batch[0] if batch else "",
        "review_iteration": 1,
        "remediation_context": "",
        "sprint_reports": [report],
        "status": "running",
        "messages": [
            f"Sprint {next_sprint}/{total} started: {len(batch)} files"
        ],
    }


# ─── Helpers ──────────────────────────────────────────────────

def _build_sprint_report(state: OrchestratorState) -> dict:
    sprint = state["current_sprint"]
    analyses = state.get("sprint_analyses", [])
    impls = state.get("sprint_implementations", [])
    reviews = state.get("sprint_reviews", [])
    batch = state.get("current_batch", [])

    passed = [r for r in reviews if r.get("passed")]
    failed = [r for r in reviews if not r.get("passed")]
    total_issues = sum(len(a.get("issues", [])) for a in analyses)

    return {
        "sprint_number": sprint,
        "total_files": len(batch),
        "files_analyzed": len(analyses),
        "files_implemented": len(impls),
        "files_passed_review": len(passed),
        "files_failed_review": len(failed),
        "total_issues_found": total_issues,
        "completed_at": datetime.now().isoformat(),
        "status": "completed",
    }


def _save_sprint_report(report: dict, cfg: dict) -> None:
    reports_dir = Path(cfg["reports_dir"])
    reports_dir.mkdir(parents=True, exist_ok=True)
    path = reports_dir / f"sprint_{report['sprint_number']}_report.json"
    write_file(str(path), json.dumps(report, indent=2))
    log.info(f"Report written: {path}")
