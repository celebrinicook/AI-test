#（============================================================================
#（  cli/main.py  ——  "前台服务员"：定义 eval-harness 这个命令
#（  
#（  本文件是整个程序的"总入口"。
#（  pyproject.toml 里写 eval-harness = "eval_harness.cli.main:app"
#（  所以当你敲 eval-harness 时，Python 会运行这个文件。
#（  
#（  它用 typer 库来解析你敲的命令。
#（  比如你敲 eval-harness run xxx.yaml，
#（  它就知道要把"run"分给 cmd_run.py，把"list"分给 cmd_list.py。
#（  
#（  职责：
#（    1. 创建 Typer 应用
#（    2. 把 run 和 list 两个子命令注册进去
#（    3. 其他什么都不干——具体逻辑在对应的 cmd_xxx.py 里
#（  
#（  谁依赖这个文件？
#（    pyproject.toml  —— 把它注册为命令行入口
#（============================================================================）

"""CLI 入口 —— 用户命令行的总闸。

用法:
    eval-harness run <suite_path>        执行测试套件
    eval-harness list                    列出所有可用评委
"""

import typer

#（ 导入两个子命令的具体实现）
from .cmd_list import list_evaluators
from .cmd_run import run

#（ 创建 Typer 应用）
#（ name="eval-harness"：命令行的名字）
#（ help：用户敲 eval-harness --help 时显示的帮助信息）
#（ no_args_is_help=True：如果用户只敲 eval-harness 不加任何参数，显示帮助）
app = typer.Typer(
    name="eval-harness",
    help="企业级 LLM 应用质量评估框架。",
    no_args_is_help=True,
)

#（ 注册两个子命令）
#（ app.command()(run)  → 把 run 函数注册为 eval-harness run）
#（ app.command(name="list")(list_evaluators) → 把 list_evaluators 注册为 eval-harness list）
app.command()(run)
app.command(name="list")(list_evaluators)