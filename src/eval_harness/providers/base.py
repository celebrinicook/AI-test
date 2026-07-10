"""Abstract base class for all LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod


class BaseProvider(ABC):
    """Abstract provider — all LLM backends implement this interface."""

    name: str = "base"

    @abstractmethod
    def complete(
        self,
        messages: list[dict[str, str]],
        model: str,
        **kwargs,
    ) -> str:
        """Send messages to the LLM and return the text response.

        Args:
            messages: Chat messages in OpenAI format.
            model: Model identifier string.
            **kwargs: Provider-specific extra parameters.

        Returns:
            The LLM's text response.
        """
        ...
