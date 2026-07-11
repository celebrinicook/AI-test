#（============================================================================
#（  report/markdown.py  ——  "写评分卡"：把结果变成 .md 文件
#（  
#（  这个文件只有一个函数 generate_markdown(result)，
#（  它把 SuiteResult 对象变成一份人类可读的 Markdown 报告。
#（  
#（  为什么需要这个文件？
#（    命令行打印的结果只能当时看，过两天就忘了。
#（    Markdown 报告可以提交到 Git 仓库，实现"评测结果版本化"。
#（    每次改了代码重新跑评测，对比两次的报告就能看出模型质量变化。
#（  
#（  谁调用这个文件？
#（    cli/cmd_run.py  —— 评测执行完后，调 generate_markdown() 生成报告
#（  
#（  输入输出：
#（    输入：SuiteResult（model/result.py 里定义的）
#（    输出：Markdown 字符串，可以写入 .md 文件
#（============================================================================）

"""Markdown 报告生成器。

生成可 Git 版本化的 Markdown 报告，包含:
  - 套件总览（总分数、通过率）
  - 每个用例的详细评分
  - ASCII 分数条 + 状态图标
"""

from __future__ import annotations

from datetime import datetime, timezone

#（ 导入 SuiteResult——报告的依据）
from eval_harness.model.result import SuiteResult


def _score_bar(score: float, width: int = 20) -> str:
    #（ 画一个 ASCII 分数条：████████░░░░░░░░░░░░ 0.40 ）
    #（ 分数越高，填充的方块越多）
    filled = round(score * width)
    bar = "█" * filled + "░" * (width - filled)
    return f"`{bar}` {score:.2f}"


def _status_icon(passed: bool) -> str:
    #（ 通过 ✅ / 失败 ❌）
    return "✅" if passed else "❌"


def generate_markdown(result: SuiteResult) -> str:
    #（ 生成完整报告。
    #（ 
    #（ 报告结构：
    #（   1. 头部：套件名、时间、模型、总分
    #（   2. 摘要表格：每个用例一行
    #（   3. 各用例详情：输入、输出、每个评委的打分

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines: list[str] = []

    #（ ---- 头部 ----）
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

    #（ ---- 摘要表格 ----）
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

    #（ ---- 各用例详情 ----）
    lines.append("## 📋 详细结果")
    lines.append("")

    for cr in result.case_results:
        status = "PASS" if cr.passed else "FAIL"
        lines.append(
            f"### {_status_icon(cr.passed)} {cr.case_name} — **{status}** "
            f"(score: {cr.overall_score:.2f})"
        )
        lines.append("")

        #（ 输入）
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

        #（ 实际输出）
        lines.append("**实际输出:**")
        lines.append(f"> {cr.actual_output}")
        lines.append("")

        #（ 各评委结果）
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

    #（ 把所有行用换行符拼接起来，返回）
    return "\n".join(lines)