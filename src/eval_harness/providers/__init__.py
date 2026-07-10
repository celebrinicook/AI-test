"""Provider layer — static compile-time registry.

All providers are explicitly imported and registered here.
Same pattern as evaluators/__init__.py — no runtime discovery,
guarantees IDE navigation and compile-time analysis.
"""

from __future__ import annotations

from .base import BaseProvider
from .openai import OpenAIProvider

# --- Static registry (same pattern as evaluators/__init__.py) -----------------

_registry: dict[str, type[BaseProvider]] = {}


def register(name: str, cls: type[BaseProvider]) -> None:
    """Register a provider class for the given name.

    Raises ValueError if the name is already taken.
    """
    if name in _registry:
        raise ValueError(f"Provider '{name}' is already registered")
    _registry[name] = cls


def get(name: str) -> type[BaseProvider]:
    """Look up a provider class by name.

    Raises KeyError if not found.
    """
    if name not in _registry:
        available = ", ".join(sorted(_registry.keys()))
        raise KeyError(f"Unknown provider '{name}'. Available: {available}")
    return _registry[name]


def list_all() -> list[str]:
    """Return all registered provider names."""
    return sorted(_registry.keys())


def create(name: str, **kwargs) -> BaseProvider:
    """Instantiate a provider by name with the given keyword arguments."""
    cls = get(name)
    return cls(**kwargs)


# --- Compile-time registration -----------------------------------------------

register("openai", OpenAIProvider)

__all__ = ["BaseProvider", "OpenAIProvider", "register", "get", "list_all", "create"]
