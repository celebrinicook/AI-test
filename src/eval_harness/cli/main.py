"""CLI 入口 —— 用户命令行的总闸。

用法:
    eval-harness run <suite_path>        执行测试套件
    eval-harness list                    列出所有可用评委
"""

import typer

from .cmd_list import list_evaluators
from .cmd_run import run

app = typer.Typer(
    name="eval-harness",
    help="企业级 LLM 应用质量评估框架。",
    no_args_is_help=True,
)

# 显式注册命令
app.command()(run)
app.command(name="list")(list_evaluators)
