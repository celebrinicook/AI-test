"""编排引擎 —— EvalHarness 的核心（异步架构）。

Runner 不自己处理数据，它的职责是"导演"——按顺序调度:
  1. 并发遍历 TestSuite 中的每个 TestCase
  2. 调 Provider 异步获取 LLM 输出
  3. 并发调每个 Evaluator 打分
  4. 汇总结果 → SuiteResult

并发模型:
  - 用例之间: asyncio.gather() 并发执行
  - 评委之间: 同一用例的多个评委并发执行
  - 并发上限: asyncio.Semaphore(5) 控制同时进行的 API 调用数
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from time import perf_counter
from typing import Any

from eval_harness.evaluators import get as get_evaluator_cls
from eval_harness.model.result import CaseResult, EvalResult, SuiteResult
from eval_harness.model.suite import EvaluatorConfig, TestCase, TestSuite
from eval_harness.providers import create as create_provider
from eval_harness.providers.base import BaseProvider

logger = logging.getLogger(__name__)

DEFAULT_CONCURRENCY = 5

# 进度回调签名: (已完成数, 总数, 用例名, 平均分)
ProgressCallback = Callable[[int, str, float], None]  # (total, case_name, score)


class Runner:
    """测试套件执行器 —— 整个框架的异步调度中心。

    Usage::

        suite = load_suite("suite.yaml")
        runner = Runner(suite)
        result = await runner.run()
    """

    def __init__(
        self,
        suite: TestSuite,
        judge_provider: BaseProvider | None = None,
        judge_model: str = "gpt-4o",
        max_concurrency: int = DEFAULT_CONCURRENCY,
        dry_run: bool = False,
        progress_callback: ProgressCallback | None = None,
    ):
        if max_concurrency < 1:
            raise ValueError("max_concurrency must be at least 1")
        self._suite = suite
        self._test_provider = create_provider(suite.provider)
        self._judge_provider = judge_provider
        self._judge_model = judge_model
        self._max_concurrency = max_concurrency
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._dry_run = dry_run
        self._progress_callback = progress_callback

    async def run(self) -> SuiteResult:
        """异步执行整个套件，返回结果。

        所有用例并发执行，同一用例的多个评委并发打分。
        """
        started_at = datetime.now(UTC)
        logger.info(
            "开始执行套件 '%s' —— %d 个用例, model=%s, provider=%s, 并发上限=%d",
            self._suite.name,
            len(self._suite.cases),
            self._suite.model,
            self._suite.provider,
            self._max_concurrency,
        )

        # Dry-run 模式: 只打印不执行
        if self._dry_run:
            logger.info("⚠️ Dry-run 模式: 不会真正调用 LLM")
            logger.info("  套件: %s", self._suite.name)
            logger.info("  模型: %s", self._suite.model)
            logger.info("  Provider: %s", self._suite.provider)
            logger.info("  用例数: %d", len(self._suite.cases))
            for i, case in enumerate(self._suite.cases, 1):
                ev_names = [e.type for e in case.evaluators]
                logger.info(
                    "  [%d/%d] %s — 评委: %s",
                    i,
                    len(self._suite.cases),
                    case.name,
                    ", ".join(ev_names),
                )
            return SuiteResult(
                suite_name=self._suite.name,
                model=self._suite.model,
                provider=self._suite.provider,
                case_results=[],
                started_at=started_at,
                finished_at=datetime.now(UTC),
            )

        tasks = [self._run_case(case) for case in self._suite.cases]
        case_results = await asyncio.gather(*tasks)

        return SuiteResult(
            suite_name=self._suite.name,
            model=self._suite.model,
            provider=self._suite.provider,
            case_results=list(case_results),
            started_at=started_at,
            finished_at=datetime.now(UTC),
        )

    async def _run_case(self, case: TestCase) -> CaseResult:
        """异步执行单个用例:
        1. 调被测 LLM 获取输出（带并发控制）
        2. 并发执行所有评委
        3. 汇总为 CaseResult
        """
        logger.info("执行用例 '%s'", case.name)

        started_at = perf_counter()
        async with self._semaphore:
            messages = case.input.to_openai_messages()
            actual_output = await self._test_provider.complete(
                messages=messages,
                model=self._suite.model,
            )

        eval_tasks = [
            self._run_evaluator(ev_config, case, actual_output) for ev_config in case.evaluators
        ]
        eval_results = list(await asyncio.gather(*eval_tasks))

        all_passed = all(r.passed for r in eval_results) if eval_results else True

        avg_score = sum(r.score for r in eval_results) / len(eval_results) if eval_results else 0

        # 回调通知 CLI 更新进度
        if self._progress_callback:
            self._progress_callback(
                len(self._suite.cases),  # total
                case.name,
                avg_score,
            )

        logger.info(
            "用例 '%s' 完成 —— %s (score=%.2f, %d 个评委)",
            case.name,
            "PASS" if all_passed else "FAIL",
            avg_score,
            len(eval_results),
        )

        return CaseResult(
            case_name=case.name,
            input=case.input,
            actual_output=actual_output,
            eval_results=eval_results,
            passed=all_passed,
            latency_ms=(perf_counter() - started_at) * 1000,
        )

    async def _run_evaluator(
        self,
        ev_config: EvaluatorConfig,
        case: TestCase,
        actual_output: str,
    ) -> EvalResult:
        """异步执行单个评委。

        Args:
            ev_config: EvaluatorConfig（含 type、params、threshold）。
            case: 测试用例。
            actual_output: 被测 LLM 的输出。

        Returns:
            EvalResult。
        """
        try:
            ev_cls = get_evaluator_cls(ev_config.type)
        except KeyError:
            logger.warning("未知评委 '%s'（用例 '%s'）", ev_config.type, case.name)
            return EvalResult(
                evaluator_type=ev_config.type,
                score=0.0,
                passed=False,
                threshold=ev_config.threshold,
                reason=f"未知评委类型: {ev_config.type}",
            )

        evaluator_kwargs: dict[str, Any] = {}
        if hasattr(ev_cls, "__init__"):
            sig = inspect.signature(ev_cls.__init__)
            if "judge_provider" in sig.parameters:
                if self._judge_provider is None:
                    self._judge_provider = create_provider("openai")
                evaluator_kwargs["judge_provider"] = self._judge_provider
            if "judge_model" in sig.parameters:
                evaluator_kwargs["judge_model"] = self._judge_model
            if "schema" in sig.parameters:
                evaluator_kwargs["schema"] = ev_config.params.get("schema")
            if "params" in sig.parameters:
                evaluator_kwargs["params"] = ev_config.params

        evaluator = ev_cls(**evaluator_kwargs)

        try:
            async with self._semaphore:
                raw = await evaluator.evaluate(case, actual_output)

            score = float(raw.get("score", 0.0))
            score = max(0.0, min(1.0, score))
            passed = score >= ev_config.threshold

            return EvalResult(
                evaluator_type=ev_config.type,
                score=score,
                passed=passed,
                threshold=ev_config.threshold,
                reason=raw.get("reason", ""),
                details=raw.get("details", {}),
            )
        except Exception as exc:
            return EvalResult(
                evaluator_type=ev_config.type,
                score=0.0,
                passed=False,
                threshold=ev_config.threshold,
                reason=f"评委抛出异常: {exc}",
            )
