from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

import pytest

from eval_harness.engine.runner import Runner
from eval_harness.model.result import CaseResult, EvalResult, SuiteResult
from eval_harness.model.suite import EvaluatorConfig, Message, TestCase, TestInput, TestSuite
from eval_harness.providers.base import BaseProvider
from eval_harness.report.baseline import compare_baseline, write_baseline
from eval_harness.report.json_report import generate_json
from eval_harness.report.junit import generate_junit_xml


class FakeProvider(BaseProvider):
    name = "fake"

    async def complete(self, messages: list[dict[str, str]], model: str, **kwargs: object) -> str:
        del messages, model, kwargs
        return '{"wrong": 1}'


def test_runner_uses_matching_json_evaluator_config(monkeypatch: pytest.MonkeyPatch) -> None:
    suite = TestSuite(
        name="json suite",
        model="fake-model",
        provider="fake",
        cases=[
            TestCase(
                name="structured response",
                input=TestInput(messages=[Message(role="user", content="hello")]),
                evaluators=[
                    EvaluatorConfig(type="safety-policy"),
                    EvaluatorConfig(
                        type="json-validator",
                        params={"schema": {"type": "object", "required": ["name"]}},
                    ),
                ],
            )
        ],
    )
    monkeypatch.setattr("eval_harness.engine.runner.create_provider", lambda _: FakeProvider())

    result = asyncio.run(Runner(suite).run())

    assert result.case_results[0].passed is False
    assert result.case_results[0].eval_results[0].passed is True
    assert result.case_results[0].eval_results[1].passed is False
    assert result.case_results[0].latency_ms is not None


def test_runner_rejects_zero_concurrency() -> None:
    suite = TestSuite(name="suite", model="fake", cases=[])
    with pytest.raises(ValueError, match="at least 1"):
        Runner(suite, max_concurrency=0)


def test_reports_and_baseline_round_trip() -> None:
    result = SuiteResult(
        suite_name="suite",
        model="fake",
        provider="fake",
        case_results=[
            CaseResult(
                case_name="case",
                input=TestInput(),
                actual_output="hello",
                eval_results=[
                    EvalResult(
                        evaluator_type="safety-policy",
                        score=1.0,
                        passed=True,
                        threshold=0.5,
                    )
                ],
                passed=True,
                latency_ms=12.0,
            )
        ],
    )
    assert json.loads(generate_json(result))["suite_name"] == "suite"
    assert 'tests="1"' in generate_junit_xml(result)

    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as temp_file:
        baseline_path = Path(temp_file.name)
    try:
        write_baseline(baseline_path, result)
        comparison = compare_baseline(baseline_path, result, max_score_drop=0.0)
        assert comparison.passed
    finally:
        baseline_path.unlink(missing_ok=True)
