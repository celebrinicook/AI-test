"""`eval-harness list` —— 列出所有已注册的评委及其描述。"""

from __future__ import annotations

import typer

from eval_harness.evaluators import list_all


def list_evaluators() -> None:
    """列出所有可用评委。"""
    from eval_harness.evaluators import get as get_eval

    names = list_all()
    if not names:
        typer.echo("没有注册任何评委。")
        return

    typer.echo(f"\n{'评委':<30} 描述")
    typer.echo("-" * 80)
    for name in names:
        cls = get_eval(name)
        desc = cls.description or "（无描述）"
        typer.echo(f"  {name:<28} {desc}")
    typer.echo("")
