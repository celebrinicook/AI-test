#（============================================================================
#（  cli/cmd_list.py  ——  "查看菜单"：列出所有可用的评委
#（  
#（  用户敲 eval-harness list 时，这个文件被执行。
#（  它做的事情很简单：从 evaluators/__init__.py 的注册表里查出所有评委，
#（  然后打印到终端。
#（  
#（  为什么要专门有个命令来列评委？
#（    因为用户在写 YAML 文件时，需要在 type: 字段填评委的名字。
#（    如果不知道有哪些评委可用，就得去翻代码。
#（    eval-harness list 就是解决这个问题的。
#（  
#（  谁调用这个文件？
#（    cli/main.py  —— 注册到 eval-harness list 子命令
#（============================================================================）

"""`eval-harness list` —— 列出所有已注册的评委及其描述。"""

from __future__ import annotations

import typer

#（ 导入 evaluators 注册表的 list_all 函数）
from eval_harness.evaluators import list_all


def list_evaluators() -> None:
    """列出所有可用评委。"""
    #（ 从注册表查出所有评委的名字）
    from eval_harness.evaluators import get as get_eval

    names = list_all()
    if not names:
        typer.echo("没有注册任何评委。")
        return

    #（ 打印评委列表，每个占一行）
    typer.echo(f"\n{'评委':<30} 描述")
    typer.echo("-" * 80)
    for name in names:
        cls = get_eval(name)          #（ 找到评委的类）
        desc = cls.description or "（无描述）"  #（ 获取描述）
        typer.echo(f"  {name:<28} {desc}")
    typer.echo("")