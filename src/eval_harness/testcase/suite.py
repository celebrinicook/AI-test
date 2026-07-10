"""Test case data models — the first-class citizens of EvalHarness."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Message(BaseModel):
    """A single chat message in OpenAI format."""

    role: str = Field(description="One of: system, user, assistant, tool")
    content: str = Field(description="Message body")


class TestInput(BaseModel):
    """The input sent to the LLM under test."""

    __test__ = False  # Not a pytest test class

    messages: list[Message] = Field(
        default_factory=list,
        description="Chat messages to send to the LLM",
    )
    system: str | None = Field(
        default=None,
        description="System prompt (concatenated as a system message if provided)",
    )
    context_docs: list[str] = Field(
        default_factory=list,
        description="Retrieval-augmented context documents for RAG evaluation",
    )

    def to_openai_messages(self) -> list[dict[str, str]]:
        """Convert to the format expected by OpenAI's chat.completions.create."""
        result: list[dict[str, str]] = []
        if self.system:
            result.append({"role": "system", "content": self.system})
        for msg in self.messages:
            result.append({"role": msg.role, "content": msg.content})
        return result


class EvaluatorConfig(BaseModel):
    """Configuration for a single evaluator within a test case."""

    type: str = Field(description="Evaluator identifier, e.g. 'llm-judge'")
    params: dict = Field(
        default_factory=dict,
        description="Evaluator-specific parameters",
    )
    threshold: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Minimum score to consider this evaluation a pass (0.0–1.0)",
    )


class TestCase(BaseModel):
    """A single test case: input + expected behavior + evaluators."""

    __test__ = False  # Not a pytest test class

    name: str = Field(description="Human-readable name for this test case")
    input: TestInput = Field(description="The input sent to the LLM under test")
    expected: str = Field(
        default="",
        description="Description of expected output behavior (used by evaluators)",
    )
    evaluators: list[EvaluatorConfig] = Field(
        default_factory=list,
        description="Evaluators to run on the LLM's output",
    )


class TestSuite(BaseModel):
    """A named collection of test cases targeting the same model/provider."""

    __test__ = False  # Not a pytest test class

    name: str = Field(description="Suite name")
    description: str = Field(default="", description="Optional suite description")
    model: str = Field(description="The LLM model to test, e.g. 'gpt-4o'")
    provider: str = Field(default="openai", description="Provider name, e.g. 'openai'")
    cases: list[TestCase] = Field(
        default_factory=list,
        description="Test cases in this suite",
    )


class EvalResult(BaseModel):
    """The result of a single evaluator on a single test case."""

    evaluator_type: str = Field(description="Which evaluator produced this result")
    score: float = Field(description="Score from 0.0 to 1.0")
    passed: bool = Field(description="Whether the score meets the threshold")
    threshold: float = Field(description="The threshold used for pass/fail")
    reason: str = Field(default="", description="Human-readable explanation")
    details: dict = Field(
        default_factory=dict,
        description="Evaluator-specific extra data",
    )


class CaseResult(BaseModel):
    """The complete result of running a single test case."""

    case_name: str
    input: TestInput
    actual_output: str = Field(description="The raw output from the LLM under test")
    eval_results: list[EvalResult] = Field(default_factory=list)
    passed: bool = Field(
        default=False,
        description="True only if ALL evaluators passed",
    )

    @property
    def overall_score(self) -> float:
        """Average score across all evaluators, or 0.0 if none."""
        if not self.eval_results:
            return 0.0
        return sum(r.score for r in self.eval_results) / len(self.eval_results)


class SuiteResult(BaseModel):
    """The complete result of running an entire test suite."""

    suite_name: str
    model: str
    provider: str
    case_results: list[CaseResult] = Field(default_factory=list)

    @property
    def overall_score(self) -> float:
        """Average across all cases (each case = average of its evaluators)."""
        if not self.case_results:
            return 0.0
        return sum(c.overall_score for c in self.case_results) / len(self.case_results)

    @property
    def passed_count(self) -> int:
        return sum(1 for c in self.case_results if c.passed)

    @property
    def total_count(self) -> int:
        return len(self.case_results)

    @property
    def pass_rate(self) -> float:
        if not self.case_results:
            return 0.0
        return self.passed_count / self.total_count
