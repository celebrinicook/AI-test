"""Markdown 报告生成器。

生成可 Git 版本化的 Markdown 报告，包含:
  - 套件总览（总分数、通过率）
  - 每个用例的详细评分
  - ASCII 分数条 + 状态图标
"""

from __future__ import annotations

from datetime import datetime, timezone

from eval_harness.model.result import SuiteResult


def _score_bar(score: float, width: int = 20) -> str:
    """绘制 ASCII 分数条: ████████░░░░░░░░░░░░ 0.40"""
    filled = round(score * width)
    bar = "█" * filled + "░" * (width - filled)
    return f"`{bar}` {score:.2f}"


def _status_icon(passed: bool) -> str:
    """通过/失败图标。"""
    return "✅" if passed else "❌"


def generate_markdown(result: SuiteResult) -> str:
    """根据 SuiteResult 生成完整的 Markdown 报告。

    Args:
        result: 套件执行结果。

    Returns:
        Markdown 字符串，可直接写入 .md 文件。
    """
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines: list[str] = []

    # ---- 头部 ----
    lines.append(f"# EvalHarness Report: {result.suite_name}")
    lines.append("")
    lines.append(f"**生成时间:** {now}")
    lines.append(f"**被测模型:** `{result.model}` via `{result.provider}`")
    lines.append(f"**总分:** {result.overall_score:.2f}")
    lines.append(
        f"**通过率:** {result.passed_count}/{result.total_count} "
        f"({result.pass_rate:.0%})"
    )
    lines.append("")

    # ---- 摘要表格 ----
    lines.append("## 📊 摘要")
    lines.append("")
    lines.append("| # | 用例 | 分数 | 状态 |")
    lines.append("|---|------|------|------|")
    for i, cr in enumerate(result.case_results, 1):
        lines.append(
            f"| {i} | {cr.case_name} | {cr.overall_score:.2f} | "
            f"{_status_icon(cr.passed)} |"
        )
    lines.append("")
    lines.append("---")
    lines.append("")

    # ---- 各用例详情 ----
    lines.append("## 📋 详细结果")
    lines.append("")

    for cr in result.case_results:
        status = "PASS" if cr.passed else "FAIL"
        lines.append(
            f"### {_status_icon(cr.passed)} {cr.case_name} — **{status}** "
            f"(score: {cr.overall_score:.2f})"
        )
        lines.append("")

        # 输入
        lines.append("**输入:**")
        lines.append("```")
        for msg in cr.input.messages:
            lines.append(f"[{msg.role}]: {msg.content}")
        if cr.input.system:
            lines.append(f"[system]: {cr.input.system}")
        if cr.input.context_docs:
            lines.append("--- 参考文档 ---")
            for doc in cr.input.context_docs:
                lines.append(f"  • {doc}")
        lines.append("```")
        lines.append("")

        # 实际输出
        lines.append("**实际输出:**")
        lines.append(f"> {cr.actual_output}")
        lines.append("")

        # 各评委结果
        lines.append("**评委结果:**")
        lines.append("")
        for ev in cr.eval_results:
            icon = _status_icon(ev.passed)
            lines.append(
                f"- {icon} **{ev.evaluator_type}**: "
                f"{_score_bar(ev.score)} (threshold: {ev.threshold})"
            )
            if ev.reason:
                lines.append(f"  - *理由:* {ev.reason}")
        lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines)
