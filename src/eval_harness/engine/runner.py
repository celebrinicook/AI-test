"""编排引擎 —— EvalHarness 的核心。

Runner 不自己处理数据，它的职责是"导演"——按顺序调度:
  1. 遍历 TestSuite 中的每个 TestCase
  2. 调 Provider 获取 LLM 输出
  3. 调每个 Evaluator 打分
  4. 汇总结果 → SuiteResult

调用关系:
  CLI → Runner.run(suite) → Provider.complete() → Evaluator.evaluate() → SuiteResult
"""

from __future__ import annotations

import inspect
import logging

from eval_harness.evaluators import get as get_evaluator_cls
from eval_harness.model.result import CaseResult, EvalResult, SuiteResult
from eval_harness.model.suite import TestCase, TestSuite
from eval_harness.providers import create as create_provider
from eval_harness.providers.base import BaseProvider

logger = logging.getLogger(__name__)


class Runner:
    """测试套件执行器 —— 整个框架的调度中心。

    Usage::

        suite = load_suite("suite.yaml")
        runner = Runner(suite)
        result = runner.run()
    """

    def __init__(
        self,
        suite: TestSuite,
        judge_provider: BaseProvider | None = None,
        judge_model: str = "gpt-4o",
    ):
        self._suite = suite
        # 被测 LLM —— 通过 Registry 按 suite.provider 名字查找并实例化
        self._test_provider = create_provider(suite.provider)
        # 评审 LLM —— 用于 LLM-as-Judge 评委
        self._judge_provider = judge_provider or create_provider("openai")
        self._judge_model = judge_model

    def run(self) -> SuiteResult:
        """执行整个套件，返回结果。"""
        logger.info(
            "开始执行套件 '%s' —— %d 个用例, model=%s, provider=%s",
            self._suite.name,
            len(self._suite.cases),
            self._suite.model,
            self._suite.provider,
        )
        case_results: list[CaseResult] = []

        for case in self._suite.cases:
            cr = self._run_case(case)
            case_results.append(cr)

        return SuiteResult(
            suite_name=self._suite.name,
            model=self._suite.model,
            provider=self._suite.provider,
            case_results=case_results,
        )

    def _run_case(self, case: TestCase) -> CaseResult:
        """执行单个用例:
        1. 调被测 LLM 获取输出
        2. 依次执行所有评委
        3. 汇总为 CaseResult
        """
        logger.info("执行用例 '%s'", case.name)

        # ---- 步骤 1: 获取被测 LLM 的输出 ----
        messages = case.input.to_openai_messages()
        actual_output = self._test_provider.complete(
            messages=messages,
            model=self._suite.model,
        )

        # ---- 步骤 2: 逐个评委打分 ----
        eval_results: list[EvalResult] = []
        for ev_config in case.evaluators:
            try:
                ev_cls = get_evaluator_cls(ev_config.type)
            except KeyError:
                logger.warning(
                    "未知评委 '%s'（用例 '%s'）", ev_config.type, case.name
                )
                eval_results.append(
                    EvalResult(
                        evaluator_type=ev_config.type,
                        score=0.0,
                        passed=False,
                        threshold=ev_config.threshold,
                        reason=f"未知评委类型: {ev_config.type}",
                    )
                )
                continue

            # 实例化评委 —— 如果构造函数需要 judge_provider / judge_model 则注入
            evaluator_kwargs: dict = {}
            if hasattr(ev_cls, "__init__"):
                sig = inspect.signature(ev_cls.__init__)
                if "judge_provider" in sig.parameters:
                    evaluator_kwargs["judge_provider"] = self._judge_provider
                if "judge_model" in sig.parameters:
                    evaluator_kwargs["judge_model"] = self._judge_model

            evaluator = ev_cls(**evaluator_kwargs)

            try:
                raw = evaluator.evaluate(case, actual_output)
                score = float(raw.get("score", 0.0))
                score = max(0.0, min(1.0, score))
                passed = score >= ev_config.threshold

                eval_results.append(
                    EvalResult(
                        evaluator_type=ev_config.type,
                        score=score,
                        passed=passed,
                        threshold=ev_config.threshold,
                        reason=raw.get("reason", ""),
                        details=raw.get("details", {}),
                    )
                )
            except Exception as exc:
                eval_results.append(
                    EvalResult(
                        evaluator_type=ev_config.type,
                        score=0.0,
                        passed=False,
                        threshold=ev_config.threshold,
                        reason=f"评委抛出异常: {exc}",
                    )
                )

        # 一个用例通过 = 所有评委都通过
        all_passed = all(r.passed for r in eval_results) if eval_results else True

        logger.info(
            "用例 '%s' 完成 —— %s (score=%.2f, %d 个评委)",
            case.name,
            "PASS" if all_passed else "FAIL",
            sum(r.score for r in eval_results) / len(eval_results) if eval_results else 0,
            len(eval_results),
        )

        return CaseResult(
            case_name=case.name,
            input=case.input,
            actual_output=actual_output,
            eval_results=eval_results,
            passed=all_passed,
        )
