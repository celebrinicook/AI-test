"""测试: Evaluator 和 Provider 静态注册表。"""

import pytest

from eval_harness.evaluators import list_all as list_evaluators
from eval_harness.evaluators import get as get_evaluator
from eval_harness.evaluators import register as register_evaluator
from eval_harness.evaluators.base import BaseEvaluator
from eval_harness.providers import create as create_provider
from eval_harness.providers import list_all as list_providers
from eval_harness.providers import get as get_provider
from eval_harness.providers import register as register_provider
from eval_harness.providers.base import BaseProvider


class _DummyEvaluator(BaseEvaluator):
    """测试用假评委 —— 永远给满分。"""

    name = "dummy"
    description = "测试用假评委"

    async def evaluate(self, case, actual_output):
        return {"score": 1.0, "reason": "永远通过", "details": {}}


class _DummyProvider(BaseProvider):
    """测试用假 Provider —— 永远返回固定文本。"""

    name = "dummy"

    async def complete(self, messages, model, **kwargs):
        return "假回复"


class TestEvaluatorRegistry:
    """Evaluator 注册表: 注册、查找、列表、防重复。"""

    def test_包含内置评委(self):
        names = list_evaluators()
        assert "llm-judge" in names

    def test_查找已注册评委(self):
        cls = get_evaluator("llm-judge")
        assert issubclass(cls, BaseEvaluator)

    def test_查找未注册评委报错(self):
        with pytest.raises(KeyError, match="未知 Evaluator 'nonexistent'"):
            get_evaluator("nonexistent")

    def test_注册新评委(self):
        register_evaluator("dummy-test", _DummyEvaluator)
        assert "dummy-test" in list_evaluators()
        assert get_evaluator("dummy-test") is _DummyEvaluator

    def test_重复注册报错(self):
        with pytest.raises(ValueError, match="已注册"):
            register_evaluator("dummy-test", _DummyEvaluator)


class TestProviderRegistry:
    """Provider 注册表: 注册、查找、列表、创建实例。"""

    def test_包含内置_provider(self):
        names = list_providers()
        assert "openai" in names

    def test_查找已注册_provider(self):
        cls = get_provider("openai")
        assert issubclass(cls, BaseProvider)

    def test_查找未注册_provider_报错(self):
        with pytest.raises(KeyError, match="未知 Provider 'nonexistent'"):
            get_provider("nonexistent")

    def test_创建已知_provider(self):
        provider = create_provider("openai", api_key="sk-test")
        assert provider.name == "openai"

    def test_注册新_provider(self):
        register_provider("dummy-prov", _DummyProvider)
        assert "dummy-prov" in list_providers()
        p = create_provider("dummy-prov")
        assert isinstance(p, _DummyProvider)
