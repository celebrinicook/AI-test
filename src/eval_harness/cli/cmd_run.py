"""`eval-harness run` — execute a test suite and produce a markdown report."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from eval_harness.engine.runner import Runner
from eval_harness.report.markdown import generate_markdown
from eval_harness.testcase.loader import load_suite

console = Console()


def run(
    suite_path: Annotated[
        str,
        typer.Argument(help="Path to the YAML test suite file"),
    ],
    output_dir: Annotated[
        str,
        typer.Option("--output", "-o", help="Output directory for reports"),
    ] = "data/reports",
    judge_model: Annotated[
        str,
        typer.Option("--judge-model", help="Model to use for LLM-as-Judge evaluation"),
    ] = "gpt-4o",
) -> None:
    """Run a test suite against an LLM and produce a markdown report.

    \b
    Example:
        eval-harness run data/datasets/sample/chatbot-quality.yaml
        eval-harness run suite.yaml -o ./my-reports --judge-model gpt-4o-mini
    """
    # 1. Load
    suite_path_obj = Path(suite_path)
    if not suite_path_obj.exists():
        console.print(f"[red]Error:[/red] File not found: {suite_path}")
        raise typer.Exit(code=1)

    console.print(f"[dim]Loading test suite:[/dim] {suite_path_obj}")
    suite = load_suite(suite_path_obj)

    console.print(
        f"[dim]Suite: {suite.name} | Model: {suite.model} | "
        f"Cases: {len(suite.cases)}[/dim]"
    )

    # 2. Run
    console.print("\n[bold cyan]Running evaluations...[/bold cyan]\n")
    runner = Runner(suite=suite, judge_model=judge_model)
    result = runner.run()

    # 3. Print live summary table
    table = Table(title="Suite Results")
    table.add_column("#", style="dim")
    table.add_column("Case")
    table.add_column("Score")
    table.add_column("Status")

    for i, cr in enumerate(result.case_results, 1):
        status = "[green]PASS[/green]" if cr.passed else "[red]FAIL[/red]"
        table.add_row(str(i), cr.case_name, f"{cr.overall_score:.2f}", status)

    console.print(table)
    console.print(
        f"\n[bold]Overall:[/bold] {result.overall_score:.2f}  "
        f"Pass: {result.passed_count}/{result.total_count} "
        f"({result.pass_rate:.0%})"
    )

    # 4. Generate markdown report
    md_content = generate_markdown(result)

    # 5. Write report
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
    report_dir = Path(output_dir) / timestamp
    report_dir.mkdir(parents=True, exist_ok=True)

    report_path = report_dir / "report.md"
    report_path.write_text(md_content, encoding="utf-8")

    console.print(f"\n[green]Report saved:[/green] {report_path}")

    # 6. Exit with non-zero if any case failed (for CI)
    if result.passed_count < result.total_count:
        raise typer.Exit(code=2)
