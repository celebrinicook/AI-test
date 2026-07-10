"""Tests for Pydantic test case / suite models."""

import pytest
from pydantic import ValidationError

from eval_harness.testcase.suite import (
    CaseResult,
    EvalResult,
    EvaluatorConfig,
    Message,
    SuiteResult,
    TestCase,
    TestInput,
    TestSuite,
)


class TestMessage:
    def test_valid_message(self):
        msg = Message(role="user", content="hello")
        assert msg.role == "user"
        assert msg.content == "hello"


class TestTestInput:
    def test_to_openai_messages_with_system(self):
        ti = TestInput(
            messages=[Message(role="user", content="hi")],
            system="You are helpful.",
        )
        msgs = ti.to_openai_messages()
        assert len(msgs) == 2
        assert msgs[0] == {"role": "system", "content": "You are helpful."}
        assert msgs[1] == {"role": "user", "content": "hi"}

    def test_to_openai_messages_no_system(self):
        ti = TestInput(
            messages=[Message(role="user", content="hi")],
        )
        msgs = ti.to_openai_messages()
        assert len(msgs) == 1
        assert msgs[0] == {"role": "user", "content": "hi"}

    def test_empty_messages(self):
        ti = TestInput()
        assert ti.to_openai_messages() == []


class TestEvaluatorConfig:
    def test_threshold_clamped(self):
        with pytest.raises(ValidationError):
            EvaluatorConfig(type="test", threshold=1.5)

    def test_default_threshold(self):
        cfg = EvaluatorConfig(type="test")
        assert cfg.threshold == 0.5


class TestCaseResult:
    def test_overall_score_average(self):
        cr = CaseResult(
            case_name="test",
            input=TestInput(),
            actual_output="hello",
            eval_results=[
                EvalResult(
                    evaluator_type="a",
                    score=0.8,
                    passed=True,
                    threshold=0.5,
                ),
                EvalResult(
                    evaluator_type="b",
                    score=0.4,
                    passed=False,
                    threshold=0.5,
                ),
            ],
        )
        assert cr.overall_score == pytest.approx(0.6)
        assert cr.passed is False  # Not all evaluators passed


class TestSuiteResult:
    def test_empty_suite(self):
        sr = SuiteResult(suite_name="empty", model="gpt-4o", provider="openai")
        assert sr.overall_score == 0.0
        assert sr.pass_rate == 0.0
        assert sr.passed_count == 0
        assert sr.total_count == 0
