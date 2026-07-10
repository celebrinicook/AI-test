"""Tests for evaluator and provider static registries."""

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
    name = "dummy"
    description = "A dummy evaluator for testing"

    def evaluate(self, case, actual_output):
        return {"score": 1.0, "reason": "always passes", "details": {}}


class _DummyProvider(BaseProvider):
    name = "dummy"

    def complete(self, messages, model, **kwargs):
        return "dummy response"


class TestEvaluatorRegistry:
    """Evaluator registry: register, get, list, and prevent duplicates."""

    def test_list_includes_builtins(self):
        names = list_evaluators()
        assert "llm-judge" in names

    def test_get_known_evaluator(self):
        cls = get_evaluator("llm-judge")
        assert issubclass(cls, BaseEvaluator)

    def test_get_unknown_evaluator_raises(self):
        with pytest.raises(KeyError, match="Unknown evaluator 'nonexistent'"):
            get_evaluator("nonexistent")

    def test_register_new_evaluator(self):
        register_evaluator("dummy-test", _DummyEvaluator)
        assert "dummy-test" in list_evaluators()
        assert get_evaluator("dummy-test") is _DummyEvaluator

    def test_register_duplicate_raises(self):
        with pytest.raises(ValueError, match="already registered"):
            register_evaluator("dummy-test", _DummyEvaluator)


class TestProviderRegistry:
    """Provider registry: register, get, list, create."""

    def test_list_includes_builtins(self):
        names = list_providers()
        assert "openai" in names

    def test_get_known_provider(self):
        cls = get_provider("openai")
        assert issubclass(cls, BaseProvider)

    def test_get_unknown_provider_raises(self):
        with pytest.raises(KeyError, match="Unknown provider 'nonexistent'"):
            get_provider("nonexistent")

    def test_create_known_provider(self):
        provider = create_provider("openai", api_key="sk-test")
        assert provider.name == "openai"

    def test_register_new_provider(self):
        register_provider("dummy-prov", _DummyProvider)
        assert "dummy-prov" in list_providers()
        p = create_provider("dummy-prov")
        assert isinstance(p, _DummyProvider)
