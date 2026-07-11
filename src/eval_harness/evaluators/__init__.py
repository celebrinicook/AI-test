#（============================================================================
#（  evaluators/__init__.py  ——  "评委注册表"（和 providers/__init__.py 一模一样）
#（  
#（  本文件和 providers/__init__.py 是完全相同的"注册表模式"。
#（  如果你已经理解了 providers 的注册表，这边就完全不需要再看了。
#（  
#（  provider 注册表做的事情：register("openai", OpenAIProvider) → 按名字创建 Provider
#（  evaluator 注册表做的事情：register("llm-judge", LLMJudgeEvaluator) → 按名字创建 Evaluator
#（  
#（  为什么需要这个注册表？
#（    和 providers 一样——engine/runner.py 要根据 YAML 中的 type 字段找到对应的 Evaluator。
#（    YAML 里写 type: "llm-judge"，runner 调 get("llm-judge") 找到 LLMJudgeEvaluator 类。
#（    加新评委只需要在这底部加一行 register()，runner.py 不用改。
#（============================================================================）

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

#（ 导入 BaseEvaluator（接口规范）和 LLMJudgeEvaluator（具体实现））
from .base import BaseEvaluator
from .llm.judge import LLMJudgeEvaluator

#（ ---- 静态注册表（与 providers/__init__.py 完全相同的模式）----）
#（ _registry 是一个字典：key = 评委名字，value = 评委类）
_registry: dict[str, type[BaseEvaluator]] = {}


def register(name: str, cls: type[BaseEvaluator]) -> None:
    """注册一个 Evaluator 类。"""
    if name in _registry:
        raise ValueError(f"Evaluator '{name}' 已注册，不能重复")
    _registry[name] = cls


def get(name: str) -> type[BaseEvaluator]:
    """按名字查找 Evaluator 类（不实例化）。"""
    if name not in _registry:
        available = ", ".join(sorted(_registry.keys()))
        raise KeyError(f"未知 Evaluator '{name}'。可用: {available}")
    return _registry[name]


def list_all() -> list[str]:
    """返回所有已注册 Evaluator 的名称。"""
    return sorted(_registry.keys())


#（ ---- 编译期注册（新增 Evaluator 在这下面加一行）----）
register("llm-judge", LLMJudgeEvaluator)