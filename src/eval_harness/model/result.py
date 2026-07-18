"""数据模型：测试执行结果。

包含:
  - EvalResult: 单个评委对单个用例的评分结果
  - CaseResult: 单个用例的完整执行结果
  - SuiteResult: 整个测试套件的执行结果
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from .suite import TestInput


class EvalResult(BaseModel):
    """单个评委对单个用例的评分结果。"""

    evaluator_type: str = Field(description="哪个评委产生的这个结果")
    score: float = Field(description="分数 0.0~1.0")
    passed: bool = Field(description="是否达到及格线")
    threshold: float = Field(description="本次评判的及格线")
    reason: str = Field(default="", description="评分理由（人类可读）")
    details: dict[str, Any] = Field(
        default_factory=dict,
        description="评委专属的附加数据（如原始 prompt、judge 回复）",
    )


class CaseResult(BaseModel):
    """单个用例的完整执行结果。"""

    case_name: str = Field(description="用例名称")
    input: TestInput = Field(description="原始输入（方便回溯）")
    actual_output: str = Field(description="被测 LLM 的原始输出")
    eval_results: list[EvalResult] = Field(default_factory=list, description="各评委打分")
    passed: bool = Field(
        default=False,
        description="所有评委都通过才算 PASS",
    )
    latency_ms: float | None = Field(
        default=None,
        ge=0.0,
        description="End-to-end case latency in milliseconds",
    )

    @property
    def overall_score(self) -> float:
        """所有评委的平均分；没有评委时返回 0.0。"""
        if not self.eval_results:
            return 0.0
        return sum(r.score for r in self.eval_results) / len(self.eval_results)


class SuiteResult(BaseModel):
    """整个测试套件的执行结果。"""

    suite_name: str = Field(description="套件名称")
    model: str = Field(description="被测模型")
    provider: str = Field(description="Provider 名称")
    case_results: list[CaseResult] = Field(default_factory=list, description="各用例结果")
    started_at: datetime | None = Field(default=None, description="UTC start time")
    finished_at: datetime | None = Field(default=None, description="UTC finish time")

    @property
    def overall_score(self) -> float:
        """所有用例平均分的平均数。"""
        if not self.case_results:
            return 0.0
        return sum(c.overall_score for c in self.case_results) / len(self.case_results)

    @property
    def passed_count(self) -> int:
        """通过的用例数。"""
        return sum(1 for c in self.case_results if c.passed)

    @property
    def total_count(self) -> int:
        """总用例数。"""
        return len(self.case_results)

    @property
    def pass_rate(self) -> float:
        """通过率 (0.0~1.0)。"""
        if not self.case_results:
            return 0.0
        return self.passed_count / self.total_count

    @property
    def total_latency_ms(self) -> float:
        return sum(case.latency_ms or 0.0 for case in self.case_results)
