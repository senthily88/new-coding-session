"""
RCA Agent — Understand → Assign → Root-Cause Analysis.

LangGraph node function: rca_node(state) -> state updates
"""
from __future__ import annotations

from datetime import datetime

from .base_agent import BaseAgent
from ..utils.file_ops import read_file, read_file_lines, get_file_info
from ..utils.config import load_config
from ..state import OrchestratorState

SYSTEM_PROMPT = """\
You are an expert code analysis agent specializing in understanding, root-cause analysis, and issue assignment.

For the given source file you MUST:
1. **UNDERSTAND** — Summarize purpose, role, dependencies, architectural patterns.
2. **IDENTIFY ISSUES** — Bugs, security vulnerabilities, performance issues, code smells, missing error handling.
3. **ROOT-CAUSE ANALYSIS** — For each issue explain *why* it exists, what triggers it, and impact.
4. **ASSIGN PRIORITY** — Rate each issue: critical / high / medium / low.
5. **RECOMMEND FIXES** — Specific, actionable fix for each issue.

Respond in **strict JSON** (no extra text):
{
  "file_path": "<path>",
  "summary": "<what the file does>",
  "language": "<detected language>",
  "dependencies": ["<imports>"],
  "issues": [
    {
      "id": "issue-1",
      "type": "<bug|security|performance|code-smell|error-handling|maintainability>",
      "severity": "<critical|high|medium|low>",
      "title": "<short title>",
      "description": "<detail>",
      "root_cause": "<why>",
      "affected_lines": "<lines>",
      "recommendation": "<fix>",
      "code_snippet": "<relevant code>"
    }
  ],
  "overall_risk": "<critical|high|medium|low>",
  "implementation_notes": "<notes for implementation agent>"
}

If no issues: return empty issues list and overall_risk "low".
Focus on real, actionable problems — not style nitpicks.\
"""


class RCAAgent(BaseAgent):
    def __init__(self):
        cfg = load_config()
        super().__init__("RCA-Agent", cfg["rca"])

    def analyze_file(self, file_path: str, sprint_num: int, file_idx: int, total: int) -> dict:
        self.log.info(f"[Sprint {sprint_num}] Analyzing {file_idx+1}/{total}: {file_path}")

        content = read_file(file_path)
        if content is None:
            return {
                "file_path": file_path,
                "status": "error",
                "error": "File not found or unreadable",
                "issues": [],
            }

        info = get_file_info(file_path)
        numbered = read_file_lines(file_path)

        user_prompt = (
            f"**File:** {file_path}\n"
            f"**Size:** {info['size'] if info else '?'} bytes | "
            f"**Ext:** {info['ext'] if info else '?'}\n"
            f"**Sprint {sprint_num}** — file {file_idx+1}/{total}\n\n"
            f"```\n{numbered}\n```\n\n"
            "Provide your complete analysis as JSON."
        )

        try:
            raw = self.call_llm(SYSTEM_PROMPT, user_prompt)
            analysis = self.parse_json(raw)
            if not analysis:
                return {
                    "file_path": file_path,
                    "status": "error",
                    "error": "Failed to parse LLM JSON",
                    "issues": [],
                }
            analysis["status"] = "completed"
            issue_count = len(analysis.get("issues", []))
            self.log.info(
                f"  ✓ {issue_count} issues, risk={analysis.get('overall_risk', '?')}"
            )
            return analysis
        except Exception as exc:
            self.log.error(f"  ✗ RCA failed: {exc}")
            return {
                "file_path": file_path,
                "status": "error",
                "error": str(exc),
                "issues": [],
            }


# ─── LangGraph Node ──────────────────────────────────────────

def rca_node(state: OrchestratorState) -> dict:
    """LangGraph node: run RCA agent on current file."""
    agent = RCAAgent()
    file_path = state["current_file_path"]
    sprint = state["current_sprint"]
    idx = state["current_file_index"]
    total = len(state["current_batch"])

    result = agent.analyze_file(file_path, sprint, idx, total)

    return {
        "rca_result": result,
        "sprint_analyses": [result],
        "messages": [
            f"[Sprint {sprint}] RCA complete for {file_path}: "
            f"{len(result.get('issues', []))} issues, "
            f"risk={result.get('overall_risk', '?')}"
        ],
    }
