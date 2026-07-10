"""Abstract base class for all evaluators."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from eval_harness.testcase.suite import TestCase, TestInput


class BaseEvaluator(ABC):
    """All evaluators inherit from this and are statically registered.

    Each evaluator measures one quality dimension of an LLM output.
    """

    name: str = "base"
    description: str = ""

    @abstractmethod
    def evaluate(
        self,
        case: "TestCase",
        actual_output: str,
    ) -> dict:
        """Evaluate the LLM's output.

        Args:
            case: The full test case (input + expected + config).
            actual_output: The raw text output from the LLM under test.

        Returns:
            A dict with keys:
                - score (float): 0.0–1.0
                - reason (str): human-readable explanation
                - details (dict): evaluator-specific extra data
        """
        ...

    def describe(self) -> str:
        """Return a human-readable description of what this evaluator measures.

        Used for agent legibility and documentation generation.
        """
        return f"{self.name}: {self.description}"
