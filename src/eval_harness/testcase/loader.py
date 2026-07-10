"""YAML test suite loader."""

from __future__ import annotations

from pathlib import Path

import yaml

from .suite import (
    EvaluatorConfig,
    Message,
    TestCase,
    TestInput,
    TestSuite,
)


def load_suite(path: str | Path) -> TestSuite:
    """Load a test suite from a YAML file.

    Args:
        path: Path to a `.yaml` or `.yml` file.

    Returns:
        A fully-parsed TestSuite.

    Raises:
        FileNotFoundError: If the file doesn't exist.
        ValueError: If the YAML is malformed or missing required fields.
    """
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Test suite file not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    if not isinstance(raw, dict):
        raise ValueError(f"Expected a YAML mapping at top level, got {type(raw).__name__}")

    if "suite" not in raw:
        raise ValueError("Missing required top-level key: 'suite'")

    suite_name = str(raw["suite"])
    model = str(raw.get("model", ""))
    provider = str(raw.get("provider", "openai"))
    description = str(raw.get("description", ""))

    cases: list[TestCase] = []
    for i, case_raw in enumerate(raw.get("cases", [])):
        if not isinstance(case_raw, dict):
            raise ValueError(f"Case #{i}: expected a mapping, got {type(case_raw).__name__}")

        # --- input ---
        input_raw = case_raw.get("input", {})
        if isinstance(input_raw, str):
            # Shorthand: plain string becomes a single user message
            messages = [Message(role="user", content=input_raw)]
            system = None
            context_docs: list[str] = []
        elif isinstance(input_raw, dict):
            msgs_raw = input_raw.get("messages", [])
            messages = [
                Message(role=m["role"], content=m["content"]) for m in msgs_raw
            ]
            system = input_raw.get("system")
            context_docs = input_raw.get("context_docs", [])
        else:
            raise ValueError(f"Case #{i}: 'input' must be str or mapping")

        test_input = TestInput(
            messages=messages,
            system=system,
            context_docs=context_docs,
        )

        # --- evaluators ---
        evaluators: list[EvaluatorConfig] = []
        for j, ev_raw in enumerate(case_raw.get("evaluators", [])):
            if not isinstance(ev_raw, dict):
                raise ValueError(
                    f"Case #{i}: evaluator #{j}: expected mapping, got {type(ev_raw).__name__}"
                )
            evaluators.append(
                EvaluatorConfig(
                    type=str(ev_raw["type"]),
                    params=ev_raw.get("params", {}),
                    threshold=float(ev_raw.get("threshold", 0.5)),
                )
            )

        cases.append(
            TestCase(
                name=str(case_raw.get("name", f"case-{i}")),
                input=test_input,
                expected=str(case_raw.get("expected", "")),
                evaluators=evaluators,
            )
        )

    return TestSuite(
        name=suite_name,
        description=description,
        model=model,
        provider=provider,
        cases=cases,
    )
