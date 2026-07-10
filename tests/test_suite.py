"""测试: Pydantic 数据模型（校验、序列化、计算属性）。"""

import pytest
from pydantic import ValidationError

from eval_harness.model.suite import (
    EvaluatorConfig,
    Message,
    TestCase,
    TestInput,
    TestSuite,
)
from eval_harness.model.result import (
    CaseResult,
    EvalResult,
    SuiteResult,
)


class TestMessage:
    """消息模型。"""

    def test_正常消息(self):
        msg = Message(role="user", content="你好")
        assert msg.role == "user"
        assert msg.content == "你好"


class TestTestInput:
    """TestInput 模型及 to_openai_messages() 转换。"""

    def test_含系统提示词的转换(self):
        ti = TestInput(
            messages=[Message(role="user", content="hi")],
            system="你很有帮助。",
        )
        msgs = ti.to_openai_messages()
        assert len(msgs) == 2
        assert msgs[0] == {"role": "system", "content": "你很有帮助。"}
        assert msgs[1] == {"role": "user", "content": "hi"}

    def test_无系统提示词的转换(self):
        ti = TestInput(
            messages=[Message(role="user", content="hi")],
        )
        msgs = ti.to_openai_messages()
        assert len(msgs) == 1
        assert msgs[0] == {"role": "user", "content": "hi"}

    def test_空消息(self):
        ti = TestInput()
        assert ti.to_openai_messages() == []


class TestEvaluatorConfig:
    """评委配置校验。"""

    def test_阈值越界(self):
        with pytest.raises(ValidationError):
            EvaluatorConfig(type="test", threshold=1.5)

    def test_默认阈值(self):
        cfg = EvaluatorConfig(type="test")
        assert cfg.threshold == 0.5


class TestCaseResult:
    """CaseResult 模型。"""

    def test_平均分计算(self):
        cr = CaseResult(
            case_name="测试",
            input=TestInput(),
            actual_output="你好",
            eval_results=[
                EvalResult(
                    evaluator_type="评委A",
                    score=0.8,
                    passed=True,
                    threshold=0.5,
                ),
                EvalResult(
                    evaluator_type="评委B",
                    score=0.4,
                    passed=False,
                    threshold=0.5,
                ),
            ],
        )
        assert cr.overall_score == pytest.approx(0.6)
        assert cr.passed is False  # 有一个评委没过


class TestSuiteResult:
    """SuiteResult 模型。"""

    def test_空套件(self):
        sr = SuiteResult(suite_name="空套件", model="gpt-4o", provider="openai")
        assert sr.overall_score == 0.0
        assert sr.pass_rate == 0.0
        assert sr.passed_count == 0
        assert sr.total_count == 0
