"""Evaluator 抽象基类 —— 异步接口。

所有评委必须继承此类并实现 async evaluate() 方法。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from eval_harness.model.suite import TestCase


class BaseEvaluator(ABC):
    """评委抽象基类 —— 对 LLM 输出的某一个质量维度异步打分。

    子类必须:
      - 设置 name（注册表中的键）
      - 设置 description（eval-harness list 显示用）
      - 实现 async evaluate(case, actual_output) → dict
    """

    name: str = "base"
    description: str = ""

    @abstractmethod
    async def evaluate(
        self,
        case: TestCase,
        actual_output: str,
    ) -> dict[str, Any]:
        """异步评测 LLM 的输出。

        Args:
            case: 完整的测试用例（含 input、expected、evaluator 配置）。
            actual_output: 被测 LLM 的原始文本输出。

        Returns:
            字典，必须包含:
              - score (float): 0.0~1.0 的分数
              - reason (str): 评分理由
              - details (dict): 评委专属附加数据
        """
        ...

    def describe(self) -> str:
        """返回评委的一句话描述，用于 eval-harness list 命令。"""
        return f"{self.name}: {self.description}"
