"""`eval-harness run` —— 异步执行测试套件，生成 Markdown 报告。

完整流程:
  YAML 文件 → load_suite() → await Runner.run() → generate_markdown() → 写入 report.md
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.progress import BarColumn, Progress, TextColumn
from rich.table import Table

from eval_harness.engine.runner import Runner
from eval_harness.io.yaml_loader import load_suite
from eval_harness.report.markdown import generate_markdown

console = Console()


def run(
    suite_path: Annotated[
        str,
        typer.Argument(help="YAML 测试套件文件路径"),
    ],
    output_dir: Annotated[
        str,
        typer.Option("--output", "-o", help="报告输出目录"),
    ] = "data/reports",
    judge_model: Annotated[
        str,
        typer.Option("--judge-model", help="LLM-as-Judge 评审所用的模型"),
    ] = "gpt-4o",
    concurrency: Annotated[
        int,
        typer.Option("--concurrency", "-c", help="并发 API 调用上限"),
    ] = 5,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="只校验 YAML 不调 API"),
    ] = False,
) -> None:
    """执行测试套件，在终端显示结果并生成 Markdown 报告。

    示例:
        eval-harness run data/datasets/sample/chatbot-quality.yaml
        eval-harness run suite.yaml -o ./reports --judge-model gpt-4o-mini -c 3
        eval-harness run suite.yaml --dry-run
    """
    # 1. 加载 YAML
    suite_path_obj = Path(suite_path)
    if not suite_path_obj.exists():
        console.print(f"[red]错误:[/red] 文件不存在: {suite_path}")
        raise typer.Exit(code=1)

    console.print(f"[dim]加载测试套件:[/dim] {suite_path_obj}")
    suite = load_suite(suite_path_obj)
    total_cases = len(suite.cases)

    console.print(
        f"[dim]套件: {suite.name} | 模型: {suite.model} | "
        f"用例数: {total_cases} | 并发上限: {concurrency}[/dim]"
    )

    if dry_run:
        console.print("\n[yellow]⚠️ Dry-run 模式 — 只校验 YAML，不调 API[/yellow]\n")
        console.print(f"[bold]套件:[/bold] {suite.name}")
        console.print(f"[bold]模型:[/bold] {suite.model}")
        console.print(f"[bold]Provider:[/bold] {suite.provider}")
        console.print(f"[bold]用例数:[/bold] {total_cases}\n")
        for i, case in enumerate(suite.cases, 1):
            ev_names = ", ".join(e.type for e in case.evaluators)
            console.print(f"  [{i}/{total_cases}] {case.name}")
            console.print(f"        评委: {ev_names}")
        console.print("\n[green]✅ YAML 校验通过，无语法错误[/green]")
        return

    # 2. 异步执行（带进度条）
    console.print("\n[bold cyan]正在执行评测...[/bold cyan]\n")

    completed = 0

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        console=console,
    ) as progress:
        task_id = progress.add_task(
            f"[cyan]评测中 0/{total_cases}", total=total_cases
        )

        def on_progress(total: int, case_name: str, score: float) -> None:
            nonlocal completed
            completed += 1
            progress.update(
                task_id,
                completed=completed,
                description=f"[cyan]评测中 {completed}/{total} — {case_name} ({score:.2f})",
            )

        async def _run_async():
            runner = Runner(
                suite=suite,
                judge_model=judge_model,
                max_concurrency=concurrency,
                progress_callback=on_progress,
            )
            return await runner.run()

        result = asyncio.run(_run_async())

    # 3. 终端实时结果表格
    table = Table(title="套件结果")
    table.add_column("#", style="dim")
    table.add_column("用例")
    table.add_column("分数")
    table.add_column("状态")

    for i, cr in enumerate(result.case_results, 1):
        status = "[green]PASS[/green]" if cr.passed else "[red]FAIL[/red]"
        table.add_row(str(i), cr.case_name, f"{cr.overall_score:.2f}", status)

    console.print(table)
    console.print(
        f"\n[bold]总分:[/bold] {result.overall_score:.2f}  "
        f"通过: {result.passed_count}/{result.total_count} "
        f"({result.pass_rate:.0%})"
    )

    # 4. 生成 Markdown 报告
    md_content = generate_markdown(result)

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
    report_dir = Path(output_dir) / timestamp
    report_dir.mkdir(parents=True, exist_ok=True)

    report_path = report_dir / "report.md"
    report_path.write_text(md_content, encoding="utf-8")

    console.print(f"\n[green]报告已保存:[/green] {report_path}")

    if result.passed_count < result.total_count:
        raise typer.Exit(code=2)
