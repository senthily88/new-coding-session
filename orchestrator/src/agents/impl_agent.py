"""
Implementation Agent — applies fixes based on RCA analysis.

LangGraph node function: impl_node(state) -> state updates
"""
from __future__ import annotations

from .base_agent import BaseAgent
from ..utils.file_ops import read_file, write_file, get_file_info
from ..utils.config import load_config
from ..state import OrchestratorState

SYSTEM_PROMPT = """\
You are an expert implementation agent. You receive a source file and an analysis report
describing issues with root-cause analysis and fix recommendations.

Your job:
1. Read the original source code carefully.
2. Apply ALL recommended fixes from the analysis.
3. If a remediation file is provided, also address those additional review failures.
4. Preserve the file's original style, indentation, and structure.
5. Do NOT add unnecessary comments, refactors, or changes beyond what's needed.
6. Ensure the result compiles/runs correctly.

Respond in **strict JSON** (no extra text):
{
  "file_path": "<path>",
  "new_content": "<full updated file content>",
  "changes_summary": "<bullet list of what you changed and why>",
  "status": "completed"
}

If there are NO issues to fix (empty issues list), respond with:
{
  "file_path": "<path>",
  "new_content": "<original content unchanged>",
  "changes_summary": "No changes needed — file has no issues.",
  "status": "skipped"
}\
"""


class ImplAgent(BaseAgent):
    def __init__(self):
        cfg = load_config()
        super().__init__("Impl-Agent", cfg["impl"])

    def implement(
        self,
        file_path: str,
        rca_result: dict,
        sprint_num: int,
        remediation_context: str = "",
    ) -> dict:
        issues = rca_result.get("issues", [])
        self.log.info(
            f"[Sprint {sprint_num}] Implementing fixes for {file_path} "
            f"({len(issues)} issues)"
        )

        original = read_file(file_path)
        if original is None:
            return {
                "file_path": file_path,
                "original_content": "",
                "new_content": "",
                "changes_summary": "",
                "status": "error",
                "error": "Cannot read source file",
            }

        # Build user prompt with analysis + optional remediation context
        analysis_json = (
            f"Issues to fix:\n"
            + "\n".join(
                f"- [{i.get('severity','?').upper()}] {i.get('title','?')}: "
                f"{i.get('recommendation','no recommendation')}"
                for i in issues
            )
            if issues
            else "No issues found — return file unchanged."
        )

        impl_notes = rca_result.get("implementation_notes", "")
        remediation_block = ""
        if remediation_context:
            remediation_block = (
                f"\n\n--- REMEDIATION (from failed code review) ---\n"
                f"{remediation_context}\n"
                f"--- END REMEDIATION ---\n"
            )

        user_prompt = (
            f"**File:** {file_path}\n"
            f"**Implementation Notes:** {impl_notes}\n"
            f"{analysis_json}\n"
            f"{remediation_block}\n"
            f"**Original Source Code:**\n```\n{original}\n```\n\n"
            "Apply all fixes and return the complete updated file as JSON."
        )

        try:
            raw = self.call_llm(SYSTEM_PROMPT, user_prompt)
            result = self.parse_json(raw)
            if not result:
                return {
                    "file_path": file_path,
                    "original_content": original,
                    "new_content": "",
                    "changes_summary": "",
                    "status": "error",
                    "error": "Failed to parse LLM JSON",
                }

            new_content = result.get("new_content", "")
            status = result.get("status", "completed")

            # Write the updated file to disk
            if status == "completed" and new_content:
                write_file(file_path, new_content)
                self.log.info(f"  ✓ File updated on disk")

            result["original_content"] = original
            result["file_path"] = file_path
            self.log.info(f"  ✓ Status={status}: {result.get('changes_summary', '')[:120]}")
            return result

        except Exception as exc:
            self.log.error(f"  ✗ Implementation failed: {exc}")
            return {
                "file_path": file_path,
                "original_content": original,
                "new_content": "",
                "changes_summary": "",
                "status": "error",
                "error": str(exc),
            }


# ─── LangGraph Node ──────────────────────────────────────────

def impl_node(state: OrchestratorState) -> dict:
    """LangGraph node: run Implementation agent on current file."""
    agent = ImplAgent()
    file_path = state["current_file_path"]
    sprint = state["current_sprint"]
    rca = state["rca_result"]
    remediation = state.get("remediation_context", "")

    result = agent.implement(file_path, rca, sprint, remediation)

    return {
        "impl_result": result,
        "sprint_implementations": [result],
        "messages": [
            f"[Sprint {sprint}] Implementation {result.get('status','?')} "
            f"for {file_path}: {result.get('changes_summary', '')[:100]}"
        ],
    }
