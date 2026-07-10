"""Typer CLI application entry point.

Usage:
    eval-harness run <suite_path>        Execute a test suite
    eval-harness list                    List available evaluators
"""

import typer

from .cmd_list import list_evaluators
from .cmd_run import run

app = typer.Typer(
    name="eval-harness",
    help="Enterprise-grade LLM application evaluation framework.",
    no_args_is_help=True,
)

# Explicitly register commands
app.command()(run)
app.command(name="list")(list_evaluators)
