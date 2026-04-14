"""
LangGraph Orchestration Graph
=============================

Flow:
  init_sprints → [loop over files]
                    ↓
                  rca_node
                    ↓
                  impl_node
                    ↓
                  review_node
                    ↓
            ┌─── review_router ───┐
            │                     │
        [passed]            [failed, iter < max]
            │                     │
            ↓                  impl_node  (retry loop)
       advance_file               ↓
            │               review_node
            │                     │
       file_router ──────── review_router ...
            │                     │
       [more files]        [failed, iter >= max]
            │                     │
            ↓                advance_file (give up on this file)
          rca_node
            ...
       [no more files]
            ↓
       advance_sprint
            ↓
       sprint_router
            │
       [more sprints]  →  rca_node (next batch)
       [all done]      →  END
"""
from __future__ import annotations

from langgraph.graph import StateGraph, END

from .state import OrchestratorState
from .agents.rca_agent import rca_node
from .agents.impl_agent import impl_node
from .agents.review_agent import review_node
from .sprint_manager import (
    init_sprints_node,
    advance_file_node,
    advance_sprint_node,
)
from .utils.logger import get_logger

log = get_logger("Graph")


# ─── Conditional edge: after review ──────────────────────────

def review_router(state: OrchestratorState) -> str:
    """
    After code review, decide:
      - "passed"        → advance to next file
      - "retry_impl"    → re-run implementation + review (iteration < max)
      - "max_retries"   → give up, advance to next file
    """
    review = state.get("review_result", {})
    passed = review.get("passed", False)
    iteration = state.get("review_iteration", 1)
    max_iter = state.get("max_review_iterations", 5)

    if passed:
        log.info(f"Review PASSED → advance file")
        return "passed"

    if iteration <= max_iter:
        log.info(f"Review FAILED (iter {iteration}/{max_iter}) → retry implementation")
        return "retry_impl"

    log.warning(f"Review FAILED — max iterations ({max_iter}) reached → skip file")
    return "max_retries"


# ─── Conditional edge: after advance_file ─────────────────────

def file_router(state: OrchestratorState) -> str:
    """
    After advancing file index:
      - "more_files"  → process next file (rca)
      - "sprint_done" → advance sprint
    """
    idx = state.get("current_file_index", 0)
    batch = state.get("current_batch", [])

    if idx < len(batch):
        return "more_files"
    return "sprint_done"


# ─── Conditional edge: after advance_sprint ───────────────────

def sprint_router(state: OrchestratorState) -> str:
    """
    After advancing sprint:
      - "more_sprints" → start next sprint (rca on first file)
      - "all_done"     → END
    """
    status = state.get("status", "")
    if status == "completed":
        return "all_done"
    return "more_sprints"


# ─── Conditional edge: after init ─────────────────────────────

def init_router(state: OrchestratorState) -> str:
    """After init, check if there are files to process."""
    if state.get("status") == "completed" or not state.get("all_files"):
        return "nothing_to_do"
    return "start_processing"


# ─── Build the graph ─────────────────────────────────────────

def build_graph() -> StateGraph:
    """
    Construct the full LangGraph orchestration graph.
    Returns a compiled graph ready to .invoke() or .stream().
    """

    graph = StateGraph(OrchestratorState)

    # ── Add nodes ──
    graph.add_node("init_sprints", init_sprints_node)
    graph.add_node("rca", rca_node)
    graph.add_node("implement", impl_node)
    graph.add_node("review", review_node)
    graph.add_node("advance_file", advance_file_node)
    graph.add_node("advance_sprint", advance_sprint_node)

    # ── Entry point ──
    graph.set_entry_point("init_sprints")

    # ── init_sprints → conditional ──
    graph.add_conditional_edges(
        "init_sprints",
        init_router,
        {
            "start_processing": "rca",
            "nothing_to_do": END,
        },
    )

    # ── rca → implement ──
    graph.add_edge("rca", "implement")

    # ── implement → review ──
    graph.add_edge("implement", "review")

    # ── review → conditional (pass / retry / max_retries) ──
    graph.add_conditional_edges(
        "review",
        review_router,
        {
            "passed": "advance_file",
            "retry_impl": "implement",     # retry loop
            "max_retries": "advance_file",  # give up
        },
    )

    # ── advance_file → conditional (more files / sprint done) ──
    graph.add_conditional_edges(
        "advance_file",
        file_router,
        {
            "more_files": "rca",
            "sprint_done": "advance_sprint",
        },
    )

    # ── advance_sprint → conditional (more sprints / all done) ──
    graph.add_conditional_edges(
        "advance_sprint",
        sprint_router,
        {
            "more_sprints": "rca",
            "all_done": END,
        },
    )

    return graph.compile()
