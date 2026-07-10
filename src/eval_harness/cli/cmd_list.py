"""`eval-harness list` — list all available evaluators."""

from __future__ import annotations

import typer

from eval_harness.evaluators import list_all


def list_evaluators() -> None:
    """List all registered evaluators with descriptions."""
    from eval_harness.evaluators import get as get_eval

    names = list_all()
    if not names:
        typer.echo("No evaluators registered.")
        return

    typer.echo(f"\n{'Evaluator':<30} Description")
    typer.echo("-" * 80)
    for name in names:
        cls = get_eval(name)
        desc = cls.description or "(no description)"
        typer.echo(f"  {name:<28} {desc}")
    typer.echo("")
