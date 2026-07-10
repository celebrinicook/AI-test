"""Orchestration engine — the heart of EvalHarness.

The Runner loads a test suite, invokes the LLM under test,
runs all evaluators, and collects results.
"""

from __future__ import annotations

import logging

from eval_harness.evaluators import get as get_evaluator_cls
from eval_harness.providers import create as create_provider
from eval_harness.providers.base import BaseProvider
from eval_harness.testcase.suite import (
    CaseResult,
    EvalResult,
    SuiteResult,
    TestCase,
    TestSuite,
)

logger = logging.getLogger(__name__)


class Runner:
    """Orchestrates test suite execution.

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
        # The LLM being tested — resolved from the static registry
        self._test_provider = create_provider(suite.provider)
        # The LLM used for evaluation (LLM-as-Judge)
        self._judge_provider = judge_provider or create_provider("openai")
        self._judge_model = judge_model

    def run(self) -> SuiteResult:
        """Execute the full suite and return results."""
        logger.info(
            "Starting suite '%s' — %d case(s), model=%s, provider=%s",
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
        """Execute a single test case.

        1. Call the LLM under test
        2. Run each evaluator
        3. Return the aggregated result
        """
        logger.info("Running case '%s'", case.name)

        # Step 1: Get the LLM's output
        messages = case.input.to_openai_messages()
        actual_output = self._test_provider.complete(
            messages=messages,
            model=self._suite.model,
        )

        # Step 2: Evaluate
        eval_results: list[EvalResult] = []
        for ev_config in case.evaluators:
            try:
                ev_cls = get_evaluator_cls(ev_config.type)
            except KeyError:
                logger.warning("Unknown evaluator '%s' for case '%s'", ev_config.type, case.name)
                eval_results.append(
                    EvalResult(
                        evaluator_type=ev_config.type,
                        score=0.0,
                        passed=False,
                        threshold=ev_config.threshold,
                        reason=f"Unknown evaluator type: {ev_config.type}",
                    )
                )
                continue

            # Instantiate evaluator (pass judge provider if it's LLM-based)
            evaluator_kwargs: dict = {}
            if hasattr(ev_cls, "__init__"):
                import inspect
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
                        reason=f"Evaluator raised exception: {exc}",
                    )
                )

        # A case passes only if ALL evaluators pass
        all_passed = all(r.passed for r in eval_results) if eval_results else True

        logger.info(
            "Case '%s' complete — %s (score=%.2f, %d evaluator(s))",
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
