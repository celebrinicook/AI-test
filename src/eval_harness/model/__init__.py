"""数据模型层 —— 定义测试套件和测试结果的"形状"。

本包只有纯数据结构 (Pydantic models)，不含任何工具函数。
工具函数（如 YAML 加载）在 ../io/ 下。
"""

from .suite import (
    EvaluatorConfig,
    Message,
    TestCase,
    TestInput,
    TestSuite,
)
from .result import (
    CaseResult,
    EvalResult,
    SuiteResult,
)

__all__ = [
    "CaseResult",
    "EvalResult",
    "EvaluatorConfig",
    "Message",
    "SuiteResult",
    "TestCase",
    "TestInput",
    "TestSuite",
]
