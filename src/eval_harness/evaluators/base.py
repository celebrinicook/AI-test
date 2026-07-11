#（============================================================================
#（  evaluators/base.py  ——  "评委设计图"（抽象基类）
#（  
#（  这个文件和 providers/base.py 是相同模式——定义接口规范。
#（  
#（  Provider 是"灶台"（调 LLM API 拿到回复），
#（  Evaluator 是"评委"（拿到 LLM 回复，评一个分）。
#（  
#（  一个 Evaluator 的核心方法就一个：evaluate(case, actual_output) → {score, reason}
#（  它拿到被测 LLM 的输出，然后根据某种规则打分。
#（  
#（  为什么需要抽象基类？
#（    和 Provider 一样：未来可能有多种评委。
#（    LLMJudgeEvaluator（调 LLM 打分）、ExactMatchEvaluator（精确匹配）...
#（    engine/runner.py 统一调 evaluator.evaluate()，不管具体是什么评委。
#（
#（  谁依赖这个文件？
#（    evaluators/llm/judge.py  —— 继承 BaseEvaluator
#（============================================================================）

"""Evaluator 抽象基类 —— 异步接口。

所有评委必须继承此类并实现 async evaluate() 方法。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

#（ TYPE_CHECKING：仅在类型检查时导入，运行时不会实际导入）
#（ 这样做是为了避免循环导入——但这里其实没这个问题，只是代码规范）
if TYPE_CHECKING:
    from eval_harness.model.suite import TestCase


class BaseEvaluator(ABC):
    #（ ABC = 抽象基类，不能直接使用，只能继承）

    #（ name: 评委的名字，比如 "llm-judge"、"exact-match"）
    #（ 这个名字会注册到 evaluators/__init__.py 的注册表里）
    name: str = "base"
    
    #（ description: 评委的描述，eval-harness list 命令会显示）
    description: str = ""

    #（ @abstractmethod：子类必须实现这个异步方法）
    @abstractmethod
    async def evaluate(
        self,
        case: "TestCase",          #（ 完整的测试用例，包含 input、expected 等）
        actual_output: str,        #（ 被测 LLM 的原始文本输出）
    ) -> dict:                     #（ 返回 {"score": 0.8, "reason": "...", "details": {...}}）
        #（ 这个函数就做一件事：拿着 LLM 的输出，评一个分。）
        #（ 
        #（ 具体怎么评分？取决于子类的实现：
        #（   - LLMJudgeEvaluator：调评审 LLM 来打分
        #（   - ExactMatchEvaluator：和期望输出精确比对
        #（   - ...其他评委
        #（
        #（ 返回值必须包含 score（0.0~1.0）和 reason（人类可读的理由））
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
        #（ 返回评委的一句话描述，用于 eval-harness list 命令）
        return f"{self.name}: {self.description}"