"""
LangGraph State Schema — the single state object flowing through the graph.

Every node reads from and writes to this TypedDict.
LangGraph manages immutable snapshots + checkpointing automatically.
"""
from __future__ import annotations

import operator
from typing import TypedDict, Optional, Annotated


class FileIssue(TypedDict, total=False):
    id: str
    type: str            # bug | security | performance | code-smell | error-handling
    severity: str        # critical | high | medium | low
    title: str
    description: str
    root_cause: str
    affected_lines: str
    recommendation: str
    code_snippet: str


class FileAnalysis(TypedDict, total=False):
    file_path: str
    summary: str
    language: str
    dependencies: list[str]
    issues: list[FileIssue]
    overall_risk: str
    implementation_notes: str
    status: str          # completed | error
    error: str


class FileImplementation(TypedDict, total=False):
    file_path: str
    original_content: str
    new_content: str
    changes_summary: str
    status: str          # completed | error | skipped
    error: str


class FileReview(TypedDict, total=False):
    file_path: str
    passed: bool
    score: int           # 0-100
    issues_found: list[str]
    suggestions: list[str]
    remediation_needed: bool
    remediation_file: str  # path to remediation file if failed
    status: str          # passed | failed | error
    error: str


class SprintReport(TypedDict, total=False):
    sprint_number: int
    total_files: int
    files_analyzed: int
    files_implemented: int
    files_passed_review: int
    files_failed_review: int
    total_issues_found: int
    started_at: str
    completed_at: str
    status: str          # completed | failed | in_progress


# ─── Main Graph State ────────────────────────────────────────

class OrchestratorState(TypedDict, total=False):
    # Sprint tracking
    current_sprint: int
    total_sprints: int
    sprint_size: int

    # All discovered files (absolute paths)
    all_files: list[str]

    # Current sprint's file batch
    current_batch: list[str]

    # Current file being processed within the batch
    current_file_index: int
    current_file_path: str

    # Agent outputs for current file
    rca_result: FileAnalysis
    impl_result: FileImplementation
    review_result: FileReview

    # Review retry tracking
    review_iteration: int
    max_review_iterations: int
    remediation_context: str   # accumulated remediation notes

    # Sprint-level accumulators (append-only via reducer)
    sprint_analyses: Annotated[list[FileAnalysis], operator.add]
    sprint_implementations: Annotated[list[FileImplementation], operator.add]
    sprint_reviews: Annotated[list[FileReview], operator.add]
    sprint_reports: Annotated[list[SprintReport], operator.add]

    # Orchestrator control
    status: str              # running | completed | failed | paused
    error: str
    messages: Annotated[list[str], operator.add]  # log trail
