#（============================================================================
#（  cli/cmd_run.py  ——  "前台接单"：执行评测的完整流程
#（  
#（  用户敲 eval-harness run xxx.yaml 时，这个文件被执行。
#（  它是整个项目的"入口流程"——把所有模块按顺序调用一遍。
#（  
#（  完整的执行流程（对照着看下面的代码）：
#（  
#（  第 1 步：load_suite("xxx.yaml")          ← io/yaml_loader.py
#（          读取 YAML，返回 TestSuite
#（  
#（  第 2 步：Runner(suite, judge_model).run()  ← engine/runner.py
#（          异步执行评测，返回 SuiteResult
#（          内部又调了：
#（            - providers/openai.py 的 complete()  → 调被测 LLM
#（            - evaluators/llm/judge.py 的 evaluate() → 调评审 LLM 打分
#（  
#（  第 3 步：generate_markdown(result)          ← report/markdown.py
#（          生成 .md 报告字符串
#（  
#（  第 4 步：写入文件、打印表格到终端
#（  
#（  你敲这一行命令，这三个模块就依次被调用。
#（  这就是"串联"——每个模块做自己的事，CLI 决定顺序。
#（
#（  谁调用这个文件？
#（    cli/main.py  —— 注册到 eval-harness run 子命令
#（============================================================================）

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
from rich.table import Table

#（ 导入 engine 的 Runner —— 真正干活的总调度）
from eval_harness.engine.runner import Runner

#（ 导入 io 的 load_suite —— 读取 YAML 文件）
from eval_harness.io.yaml_loader import load_suite

#（ 导入 report 的 generate_markdown —— 生成 .md 报告）
from eval_harness.report.markdown import generate_markdown

#（ 创建一个 Rich 控制台，用来打印彩色文字）
console = Console()


def run(
    #（ ---- 这是 eval-harness run 的参数 ----）
    #（ Annotated 是 Python 的类型标注，typer 用它来解析命令行参数）
    
    suite_path: Annotated[
        str,
        typer.Argument(help="YAML 测试套件文件路径"),
    ],
    #（ 必填参数：YAML 文件路径）
    #（ 你敲 eval-harness run xxx.yaml，xxx.yaml 就是 suite_path）
    
    output_dir: Annotated[
        str,
        typer.Option("--output", "-o", help="报告输出目录"),
    ] = "data/reports",
    #（ 可选参数：--output 或 -o，指定报告存哪里）
    #（ 默认存到 data/reports/ 目录）
    
    judge_model: Annotated[
        str,
        typer.Option("--judge-model", help="LLM-as-Judge 评审所用的模型"),
    ] = "gpt-4o",
    #（ 可选参数：--judge-model，指定评审 LLM 的模型名）
    #（ 默认用 gpt-4o）
    
    concurrency: Annotated[
        int,
        typer.Option("--concurrency", "-c", help="并发 API 调用上限"),
    ] = 5,
    #（ 可选参数：--concurrency 或 -c，控制并发数）
    #（ 默认 5 个同时跑）
) -> None:
    """执行测试套件，在终端显示结果并生成 Markdown 报告。"""

    #（ ================================================================）
    #（ 第 1 步：加载 YAML 文件 → TestSuite 对象）
    #（ ================================================================）
    
    suite_path_obj = Path(suite_path)
    
    #（ 检查文件是否存在）
    if not suite_path_obj.exists():
        console.print(f"[red]错误:[/red] 文件不存在: {suite_path}")
        raise typer.Exit(code=1)

    console.print(f"[dim]加载测试套件:[/dim] {suite_path_obj}")
    
    #（ 调 io/yaml_loader.py 的 load_suite()）
    #（ 这一步把 YAML 文本变成了 Python 的 TestSuite 对象）
    suite = load_suite(suite_path_obj)

    console.print(
        f"[dim]套件: {suite.name} | 模型: {suite.model} | "
        f"用例数: {len(suite.cases)} | 并发上限: {concurrency}[/dim]"
    )

    #（ ================================================================）
    #（ 第 2 步：异步执行评测）
    #（ ================================================================）
    
    console.print("\n[bold cyan]正在执行评测...[/bold cyan]\n")

    #（ 定义一个内部异步函数，因为 typer 的 run() 是同步函数）
    #（ 我们需要在里面 await Runner.run()）
    async def _run_async():
        #（ 创建 Runner 实例）
        #（ Runner 需要：TestSuite + 评审模型 + 并发上限）
        runner = Runner(
            suite=suite,
            judge_model=judge_model,
            max_concurrency=concurrency,
        )
        
        #（ 调 Runner.run() —— 这个是异步的）
        #（ Runner.run() 内部会：
        #（   1. 并发执行所有用例
        #（   2. 每个用例调 Provider 拿 LLM 回复
        #（   3. 每个用例并发调 Evaluator 打分
        #（   4. 返回 SuiteResult）
        return await runner.run()

    #（ asyncio.run() 是 Python 的"启动异步事件循环"的函数）
    #（ 它运行 _run_async() 这个异步函数，等待它完成）
    result = asyncio.run(_run_async())

    #（ ================================================================）
    #（ 第 3 步：在终端打印结果表格）
    #（ ================================================================）
    
    #（ 用 Rich 库创建表格）
    table = Table(title="套件结果")
    table.add_column("#", style="dim")
    table.add_column("用例")
    table.add_column("分数")
    table.add_column("状态")

    #（ 每个用例一行）
    for i, cr in enumerate(result.case_results, 1):
        status = "[green]PASS[/green]" if cr.passed else "[red]FAIL[/red]"
        table.add_row(str(i), cr.case_name, f"{cr.overall_score:.2f}", status)

    #（ 打印表格）
    console.print(table)
    console.print(
        f"\n[bold]总分:[/bold] {result.overall_score:.2f}  "
        f"通过: {result.passed_count}/{result.total_count} "
        f"({result.pass_rate:.0%})"
    )

    #（ ================================================================）
    #（ 第 4 步：生成 Markdown 报告，写入文件）
    #（ ================================================================）
    
    #（ 调 report/markdown.py 的 generate_markdown()）
    #（ SuiteResult → Markdown 字符串）
    md_content = generate_markdown(result)

    #（ 按时间戳创建目录，比如 data/reports/2026-07-11_16-30-00/）
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
    report_dir = Path(output_dir) / timestamp
    report_dir.mkdir(parents=True, exist_ok=True)

    #（ 写入 report.md 文件）
    report_path = report_dir / "report.md"
    report_path.write_text(md_content, encoding="utf-8")

    console.print(f"\n[green]报告已保存:[/green] {report_path}")

    #（ ================================================================）
    #（ 第 5 步：如果有任何一个用例失败，退出码设为 2）
    #（ ================================================================）
    #（ 这在 CI（持续集成）中很有用——如果评测不通过，CI 会报错）
    if result.passed_count < result.total_count:
        raise typer.Exit(code=2)