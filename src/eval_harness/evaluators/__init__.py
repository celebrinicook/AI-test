"""Evaluator 层 —— 评委抽象 + 编译期静态注册表。

Evaluator 是"打分的评委"：
  - 拿到被测 LLM 的输出
  - 按照用例中定义的评分标准 (rubric / threshold)
  - 返回分数 + 通过/失败 + 理由

新增 Evaluator 只需两步：
  1. 继承 BaseEvaluator，实现 evaluate()
  2. 在本文件底部加一行 register("xxx", XxxEvaluator)
"""

from __future__ import annotations

from .base import BaseEvaluator
from .llm.judge import LLMJudgeEvaluator
from .quality.json_validator import JSONSchemaEvaluator
from .rag.faithfulness import FaithfulnessEvaluator
from .safety.policy import SafetyPolicyEvaluator

_registry: dict[str, type[BaseEvaluator]] = {}


def register(name: str, cls: type[BaseEvaluator]) -> None:
    """注册一个 Evaluator 类。

    Raises:
        ValueError: 名字已存在。
    """
    if name in _registry:
        raise ValueError(f"Evaluator '{name}' 已注册，不能重复")
    _registry[name] = cls


def get(name: str) -> type[BaseEvaluator]:
    """按名字查找 Evaluator 类（不实例化）。

    Raises:
        KeyError: 名字未注册。
    """
    if name not in _registry:
        available = ", ".join(sorted(_registry.keys()))
        raise KeyError(f"未知 Evaluator '{name}'。可用: {available}")
    return _registry[name]


def list_all() -> list[str]:
    """返回所有已注册 Evaluator 的名称。"""
    return sorted(_registry.keys())


register("llm-judge", LLMJudgeEvaluator)
register("faithfulness", FaithfulnessEvaluator)
register("json-validator", JSONSchemaEvaluator)
register("safety-policy", SafetyPolicyEvaluator)
