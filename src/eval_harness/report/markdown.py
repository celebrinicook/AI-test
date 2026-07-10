"""Markdown report generator.

Produces a version-controllable markdown report that can be
checked into the repository alongside the test suite.
"""

from __future__ import annotations

from datetime import datetime, timezone

from eval_harness.testcase.suite import CaseResult, EvalResult, SuiteResult


def _score_bar(score: float, width: int = 20) -> str:
    """Render a simple ASCII score bar: ████████░░░░░░░░░░░░ 0.40"""
    filled = round(score * width)
    bar = "█" * filled + "░" * (width - filled)
    return f"`{bar}` {score:.2f}"


def _status_icon(passed: bool) -> str:
    return "✅" if passed else "❌"


def generate_markdown(result: SuiteResult) -> str:
    """Generate a comprehensive markdown report.

    Args:
        result: The complete suite execution result.

    Returns:
        A markdown string suitable for writing to a file.
    """
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines: list[str] = []

    # --- Header ---
    lines.append(f"# EvalHarness Report: {result.suite_name}")
    lines.append("")
    lines.append(f"**Generated:** {now}")
    lines.append(f"**Model under test:** `{result.model}` via `{result.provider}`")
    lines.append(f"**Overall Score:** {result.overall_score:.2f}")
    lines.append(f"**Pass Rate:** {result.passed_count}/{result.total_count} ({result.pass_rate:.0%})")
    lines.append("")

    # --- Summary table ---
    lines.append("## 📊 Summary")
    lines.append("")
    lines.append(f"| # | Case | Score | Status |")
    lines.append(f"|---|------|-------|--------|")
    for i, cr in enumerate(result.case_results, 1):
        lines.append(
            f"| {i} | {cr.case_name} | {cr.overall_score:.2f} | {_status_icon(cr.passed)} |"
        )
    lines.append("")
    lines.append("---")
    lines.append("")

    # --- Per-case details ---
    lines.append("## 📋 Detailed Results")
    lines.append("")

    for cr in result.case_results:
        status = "PASS" if cr.passed else "FAIL"
        lines.append(f"### {_status_icon(cr.passed)} {cr.case_name} — **{status}** (score: {cr.overall_score:.2f})")
        lines.append("")
        lines.append("**Input:**")
        lines.append("```")
        for msg in cr.input.messages:
            lines.append(f"[{msg.role}]: {msg.content}")
        if cr.input.system:
            lines.append(f"[system]: {cr.input.system}")
        if cr.input.context_docs:
            lines.append("--- reference docs ---")
            for doc in cr.input.context_docs:
                lines.append(f"  • {doc}")
        lines.append("```")
        lines.append("")

        lines.append("**Actual Output:**")
        lines.append(f"> {cr.actual_output}")
        lines.append("")

        lines.append("**Evaluator Results:**")
        lines.append("")
        for ev in cr.eval_results:
            icon = _status_icon(ev.passed)
            lines.append(f"- {icon} **{ev.evaluator_type}**: {_score_bar(ev.score)} (threshold: {ev.threshold})")
            if ev.reason:
                lines.append(f"  - *Reason:* {ev.reason}")
        lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines)
