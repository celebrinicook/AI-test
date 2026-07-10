"""Evaluator layer — static compile-time registry.

All evaluators are explicitly imported and registered here.
No runtime discovery — guarantees IDE navigation and compile-time analysis.
"""

from __future__ import annotations

from .base import BaseEvaluator
from .llm.judge import LLMJudgeEvaluator

# --- Static registry ---------------------------------------------------------

_registry: dict[str, type[BaseEvaluator]] = {}


def register(name: str, cls: type[BaseEvaluator]) -> None:
    """Register an evaluator class for the given name."""
    if name in _registry:
        raise ValueError(f"Evaluator '{name}' is already registered")
    _registry[name] = cls


def get(name: str) -> type[BaseEvaluator]:
    """Look up an evaluator class by name.

    Raises KeyError if not found.
    """
    if name not in _registry:
        available = ", ".join(sorted(_registry.keys()))
        raise KeyError(f"Unknown evaluator '{name}'. Available: {available}")
    return _registry[name]


def list_all() -> list[str]:
    """Return all registered evaluator names."""
    return sorted(_registry.keys())


# --- Compile-time registration -----------------------------------------------

register("llm-judge", LLMJudgeEvaluator)
