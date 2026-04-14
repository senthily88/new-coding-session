#!/usr/bin/env python3
"""
Multi-Agent Sprint Orchestrator — Entry Point
==============================================

Usage:
  python -m src.main                  # start from current sprint
  python -m src.main --resume         # resume from last completed sprint
  python -m src.main --status         # show current status
  python -m src.main --reset          # reset to sprint 1
  python -m src.main --dry-run        # discover files, show plan, don't execute

The orchestrator runs an infinite loop processing sprints until all files
are done. Each sprint goes through:

  RCA Agent → Implementation Agent → Code Review Agent
                     ↑                      │
                     └── retry (max 5) ─────┘

Progress is persisted to .env so you can stop and resume at any time.
"""
from __future__ import annotations

import argparse
import json
import sys
import math
from datetime import datetime
from pathlib import Path

from .utils.config import load_config, persist_env
from .utils.file_ops import discover_files, ensure_dir
from .utils.logger import get_logger
from .graph import build_graph

log = get_logger("Main")


def show_status() -> None:
    """Print current orchestrator status from .env."""
    cfg = load_config()
    all_files = discover_files(
        cfg["target_file_patterns"],
        cfg["exclude_patterns"],
        cfg["target_base_dir"],
    )
    total = math.ceil(len(all_files) / cfg["sprint_size"]) if all_files else 0

    print("\n╔══════════════════════════════════════════════╗")
    print("║     MULTI-AGENT SPRINT ORCHESTRATOR          ║")
    print("╠══════════════════════════════════════════════╣")
    print(f"║  Status:            {cfg['orchestrator_status']:<24} ║")
    print(f"║  Total files:       {len(all_files):<24} ║")
    print(f"║  Sprint size:       {cfg['sprint_size']:<24} ║")
    print(f"║  Total sprints:     {total:<24} ║")
    print(f"║  Current sprint:    {cfg['current_sprint']:<24} ║")
    print(f"║  Last completed:    {cfg['last_completed_sprint']:<24} ║")
    print(f"║  Last file:         {cfg['last_processed_file'][:24]:<24} ║")
    print("╠══════════════════════════════════════════════╣")
    print(f"║  RCA model:         {cfg['rca']['model']:<24} ║")
    print(f"║  Impl model:        {cfg['impl']['model']:<24} ║")
    print(f"║  Review model:      {cfg['review']['model']:<24} ║")
    print(f"║  Max review iters:  {cfg['max_review_iterations']:<24} ║")
    print("╚══════════════════════════════════════════════╝\n")


def dry_run() -> None:
    """Discover files and show the sprint plan without executing."""
    cfg = load_config()
    all_files = discover_files(
        cfg["target_file_patterns"],
        cfg["exclude_patterns"],
        cfg["target_base_dir"],
    )
    sprint_size = cfg["sprint_size"]
    total_sprints = math.ceil(len(all_files) / sprint_size) if all_files else 0

    print(f"\n🔍 Dry Run — {len(all_files)} files, {total_sprints} sprints\n")
    for s in range(total_sprints):
        start = s * sprint_size
        end = min(start + sprint_size, len(all_files))
        batch = all_files[start:end]
        print(f"  Sprint {s+1}: {len(batch)} files")
        for f in batch[:5]:
            print(f"    • {f}")
        if len(batch) > 5:
            print(f"    ... and {len(batch) - 5} more")
    print()


def reset() -> None:
    """Reset orchestrator state to sprint 1."""
    persist_env({
        "CURRENT_SPRINT": "1",
        "TOTAL_SPRINTS": "0",
        "LAST_COMPLETED_SPRINT": "0",
        "LAST_PROCESSED_FILE": "",
        "ORCHESTRATOR_STATUS": "idle",
    })
    print("✓ Orchestrator reset to sprint 1")


def run(resume: bool = False) -> None:
    """
    Main execution — build graph and run until all sprints complete.
    This is the infinite loop: it will not stop until every sprint is done.
    """
    cfg = load_config()

    if resume:
        last = cfg["last_completed_sprint"]
        if last > 0:
            persist_env({"CURRENT_SPRINT": str(last + 1)})
            log.info(f"Resuming from sprint {last + 1}")

    # Ensure output directories
    for d in [cfg["output_dir"], cfg["remediation_dir"], cfg["reports_dir"]]:
        ensure_dir(d)

    log.info("=" * 60)
    log.info("MULTI-AGENT SPRINT ORCHESTRATOR — STARTING")
    log.info("=" * 60)

    show_status()

    # Build the LangGraph
    graph = build_graph()

    # Initial state — everything empty; init_sprints_node fills it
    initial_state = {
        "current_sprint": cfg["current_sprint"],
        "total_sprints": 0,
        "sprint_size": cfg["sprint_size"],
        "all_files": [],
        "current_batch": [],
        "current_file_index": 0,
        "current_file_path": "",
        "rca_result": {},
        "impl_result": {},
        "review_result": {},
        "review_iteration": 1,
        "max_review_iterations": cfg["max_review_iterations"],
        "remediation_context": "",
        "sprint_analyses": [],
        "sprint_implementations": [],
        "sprint_reviews": [],
        "sprint_reports": [],
        "status": "idle",
        "error": "",
        "messages": [],
    }

    log.info("Launching LangGraph orchestration...")

    try:
        # Stream for real-time progress visibility
        for step_output in graph.stream(initial_state, {"recursion_limit": 999999}):
            # step_output is {node_name: state_update}
            for node_name, updates in step_output.items():
                msgs = updates.get("messages", [])
                for m in msgs:
                    log.info(f"[{node_name}] {m}")

                status = updates.get("status", "")
                if status == "completed":
                    log.info("=" * 60)
                    log.info("ORCHESTRATION COMPLETE")
                    log.info("=" * 60)
                elif status == "failed":
                    log.error(f"ORCHESTRATION FAILED: {updates.get('error', '?')}")

    except KeyboardInterrupt:
        log.warning("Interrupted by user — progress saved to .env")
        persist_env({"ORCHESTRATOR_STATUS": "paused"})
        sys.exit(1)
    except Exception as exc:
        log.error(f"Fatal error: {exc}", exc_info=True)
        persist_env({"ORCHESTRATOR_STATUS": "failed"})
        raise


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Multi-Agent Sprint Orchestrator"
    )
    parser.add_argument("--resume", action="store_true", help="Resume from last completed sprint")
    parser.add_argument("--status", action="store_true", help="Show current status")
    parser.add_argument("--reset", action="store_true", help="Reset to sprint 1")
    parser.add_argument("--dry-run", action="store_true", help="Show plan without executing")

    args = parser.parse_args()

    if args.status:
        show_status()
    elif args.reset:
        reset()
    elif args.dry_run:
        dry_run()
    else:
        run(resume=args.resume)


if __name__ == "__main__":
    main()
