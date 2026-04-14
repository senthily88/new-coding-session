"""
Code Review Agent — reviews implementation, pass/fail, generates remediation.

LangGraph node function: review_node(state) -> state updates
"""
from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime

from .base_agent import BaseAgent
from ..utils.file_ops import read_file, write_file
from ..utils.config import load_config
from ..state import OrchestratorState

SYSTEM_PROMPT = """\
You are a senior code review agent. You receive:
- The original analysis (issues + recommendations)
- The implementation result (what was changed)
- The current file content after changes

Your job:
1. Verify every issue from the analysis was properly addressed.
2. Check for NEW bugs, regressions, or problems introduced by the changes.
3. Verify code correctness, security, and best practices.
4. Score the implementation 0-100.

PASS criteria: score >= 80 AND no critical/high issues remaining.
FAIL criteria: score < 80 OR any critical/high issue unresolved or newly introduced.

Respond in **strict JSON**:
{
  "file_path": "<path>",
  "passed": true/false,
  "score": <0-100>,
  "issues_found": ["<list of remaining or new issues>"],
  "suggestions": ["<improvement suggestions>"],
  "remediation_needed": true/false,
  "remediation_details": "<if failed: detailed instructions for the implementation agent to fix the remaining issues — be very specific about what to change>",
  "status": "passed" or "failed"
}

Be strict but fair. If the implementation correctly addresses all issues, pass it.\
"""


class ReviewAgent(BaseAgent):
    def __init__(self):
        cfg = load_config()
        super().__init__("Review-Agent", cfg["review"])
        self._cfg = cfg

    def review_file(
        self,
        file_path: str,
        rca_result: dict,
        impl_result: dict,
        sprint_num: int,
        iteration: int,
    ) -> dict:
        self.log.info(
            f"[Sprint {sprint_num}] Reviewing {file_path} (iteration {iteration})"
        )

        current_content = read_file(file_path)
        if current_content is None:
            return {
                "file_path": file_path,
                "passed": False,
                "score": 0,
                "issues_found": ["Cannot read file"],
                "suggestions": [],
                "remediation_needed": False,
                "status": "error",
                "error": "File unreadable",
            }

        issues_summary = "\n".join(
            f"- [{i.get('severity','')}] {i.get('title','')}: {i.get('recommendation','')}"
            for i in rca_result.get("issues", [])
        )

        user_prompt = (
            f"**File:** {file_path}\n"
            f"**Review iteration:** {iteration}\n\n"
            f"**Original Analysis Issues:**\n{issues_summary or 'None'}\n\n"
            f"**Implementation Changes Summary:**\n"
            f"{impl_result.get('changes_summary', 'N/A')}\n\n"
            f"**Current File Content:**\n```\n{current_content}\n```\n\n"
            "Review the code and respond with your assessment as JSON."
        )

        try:
            raw = self.call_llm(SYSTEM_PROMPT, user_prompt)
            review = self.parse_json(raw)
            if not review:
                return {
                    "file_path": file_path,
                    "passed": False,
                    "score": 0,
                    "issues_found": ["Failed to parse review response"],
                    "suggestions": [],
                    "remediation_needed": True,
                    "status": "error",
                    "error": "Parse failure",
                }

            passed = review.get("passed", False)
            score = review.get("score", 0)
            review["file_path"] = file_path
            review["status"] = "passed" if passed else "failed"

            # If failed: write remediation file
            if not passed and review.get("remediation_needed", True):
                rem_path = self._write_remediation(
                    file_path, review, sprint_num, iteration
                )
                review["remediation_file"] = rem_path

            self.log.info(
                f"  {'✓ PASSED' if passed else '✗ FAILED'} "
                f"score={score} issues={len(review.get('issues_found', []))}"
            )
            return review

        except Exception as exc:
            self.log.error(f"  ✗ Review failed: {exc}")
            return {
                "file_path": file_path,
                "passed": False,
                "score": 0,
                "issues_found": [str(exc)],
                "suggestions": [],
                "remediation_needed": True,
                "status": "error",
                "error": str(exc),
            }

    def _write_remediation(
        self, file_path: str, review: dict, sprint_num: int, iteration: int
    ) -> str:
        """Write a remediation file so the impl agent knows what to fix next."""
        cfg = self._cfg
        rem_dir = Path(cfg["remediation_dir"])
        rem_dir.mkdir(parents=True, exist_ok=True)

        safe_name = Path(file_path).name.replace(".", "_")
        rem_file = rem_dir / f"sprint{sprint_num}_{safe_name}_iter{iteration}.json"

        remediation_data = {
            "file_path": file_path,
            "sprint": sprint_num,
            "iteration": iteration,
            "timestamp": datetime.now().isoformat(),
            "score": review.get("score", 0),
            "issues_found": review.get("issues_found", []),
            "suggestions": review.get("suggestions", []),
            "remediation_details": review.get("remediation_details", ""),
        }

        write_file(str(rem_file), json.dumps(remediation_data, indent=2))
        self.log.info(f"  📝 Remediation file: {rem_file}")
        return str(rem_file)


# ─── LangGraph Node ──────────────────────────────────────────

def review_node(state: OrchestratorState) -> dict:
    """LangGraph node: run Code Review agent on current file."""
    agent = ReviewAgent()
    file_path = state["current_file_path"]
    sprint = state["current_sprint"]
    rca = state["rca_result"]
    impl = state["impl_result"]
    iteration = state.get("review_iteration", 1)

    result = agent.review_file(file_path, rca, impl, sprint, iteration)

    updates: dict = {
        "review_result": result,
        "sprint_reviews": [result],
        "messages": [
            f"[Sprint {sprint}] Review iter {iteration} "
            f"{'PASSED' if result.get('passed') else 'FAILED'} "
            f"for {file_path} (score={result.get('score', 0)})"
        ],
    }

    # If failed, build remediation context for next impl iteration
    if not result.get("passed", False):
        rem_context = (
            f"Review iteration {iteration} FAILED (score={result.get('score', 0)}).\n"
            f"Issues: {json.dumps(result.get('issues_found', []))}\n"
            f"Suggestions: {json.dumps(result.get('suggestions', []))}\n"
            f"Details: {result.get('remediation_details', '')}\n"
        )
        existing = state.get("remediation_context", "")
        updates["remediation_context"] = existing + "\n" + rem_context
        updates["review_iteration"] = iteration + 1

    return updates
