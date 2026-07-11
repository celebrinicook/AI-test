#（============================================================================
#（  engine/runner.py  ——  "厨师长"：整个框架的调度中心
#（  
#（  这是整个 EvalHarness 最核心的一个文件。
#（  前面 model/、providers/、evaluators/、io/ 都是"零件"，
#（  本文件负责把这些零件串联起来，让它们协同工作。
#（  
#（  Runner 的职责：
#（    1. 拿到 TestSuite（哪个模型、哪些用例）
#（    2. 创建 Provider（灶台）—— 真正调 LLM API 的人
#（    3. 遍历每个用例，并发执行：
#（       步骤A：调 Provider 的 complete() → 拿 LLM 回复
#（       步骤B：调每个 Evaluator 的 evaluate() → 拿评分
#（    4. 汇总结果 → 返回 SuiteResult
#（  
#（  关键理解：Runner 自己不动手，它只"指挥"。
#（    - 它不调 API（Provider 调）
#（    - 它不打分（Evaluator 打）
#（    - 它只负责"先调谁、再调谁、并发调"的调度逻辑
#（
#（  要理解这个文件，你需要先理解：
#（    model/suite.py   —— TestSuite / TestCase 的定义
#（    model/result.py  —— CaseResult / SuiteResult 的定义
#（    providers/       —— create_provider() 创建 Provider 实例
#（    evaluators/      —— get_evaluator_cls() 查找指定名字的评委
#（============================================================================）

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

import asyncio  #（ Python 异步框架，用来做并发）
import inspect  #（ 检查对象的内部结构，比如看一个函数需要哪些参数）
import logging

#（ 导入 evaluators 的 get 函数——用来根据名字找评委类）
from eval_harness.evaluators import get as get_evaluator_cls

#（ 导入 model/result.py 的结果模型——用来装执行结果）
from eval_harness.model.result import CaseResult, EvalResult, SuiteResult

#（ 导入 model/suite.py 的数据模型——输入数据）
from eval_harness.model.suite import TestCase, TestSuite

#（ 导入 providers/__init__.py 的 create 函数——用来创建 Provider 实例）
from eval_harness.providers import create as create_provider

#（ 导入 BaseProvider——用于类型标注，不依赖具体实现）
from eval_harness.providers.base import BaseProvider

logger = logging.getLogger(__name__)

#（ 默认并发上限：同时最多 5 个 LLM API 调用在跑）
#（ 太少了效率低，太多了可能被 API 限流）
DEFAULT_CONCURRENCY = 5


class Runner:
    #（ Runner 是"总调度"。
    #（ 
    #（ 它自己不干活，它负责指挥。
    #（ 具体工作分给 Provider（调 LLM）和 Evaluator（打分）。

    def __init__(
        self,
        suite: TestSuite,                              #（ 要执行的测试套件）
        judge_provider: BaseProvider | None = None,     #（ 评审用的 LLM Provider）
        judge_model: str = "gpt-4o",                    #（ 评审用的模型）
        max_concurrency: int = DEFAULT_CONCURRENCY,      #（ 并发上限）
    ):
        #（ 保存套件引用）
        self._suite = suite

        #（ 创建"被测 LLM"的 Provider）
        #（ 关键链：suite.provider = YAML 里写的 "openai"）
        #（ → create_provider("openai") → providers/__init__.py 的 create()）
        #（ → 从注册表找到 OpenAIProvider → 返回 OpenAIProvider() 实例）
        self._test_provider = create_provider(suite.provider)

        #（ 创建"评审 LLM"的 Provider，默认也是 OpenAI）
        self._judge_provider = judge_provider or create_provider("openai")
        self._judge_model = judge_model

        #（ 创建一个信号量（Semaphore），用来控制并发数）
        #（ 最多 max_concurrency 个 API 调用同时进行）
        self._semaphore = asyncio.Semaphore(max_concurrency)

    async def run(self) -> SuiteResult:
        #（ 这是 Runner 的主入口方法。
        #（ 外部代码调这个方法，就能执行整个测试套件。
        #（ 
        #（ 流程：
        #（   1. 为每个用例创建一个任务（_run_case）
        #（   2. 用 asyncio.gather 并发执行所有任务
        #（   3. 汇总结果 → SuiteResult
        #（
        #（ 为什么用 async？
        #（   因为 LLM API 调用是 I/O 密集型（发 HTTP 请求、等回复）。
        #（   如果串行执行：3 个用例 × 5 秒 = 15 秒。
        #（   并发执行：5 秒（3 个同时跑）。
        #（   这就是异步并发带来的性能提升。

        logger.info(
            "开始执行套件 '%s' —— %d 个用例, model=%s, provider=%s, 并发上限=%d",
            self._suite.name,
            len(self._suite.cases),
            self._suite.model,
            self._suite.provider,
            self._semaphore._value,  # type: ignore[attr-defined]
        )

        #（ 为每个用例创建一个"协程"（可以理解为"待执行的任务"））
        #（ 这行代码没有真正执行，只是创建了任务列表）
        tasks = [self._run_case(case) for case in self._suite.cases]

        #（ asyncio.gather() = 并发执行所有任务）
        #（ 它会等待所有任务都完成，然后返回结果列表）
        case_results = await asyncio.gather(*tasks)

        #（ 组装 SuiteResult，返回）
        return SuiteResult(
            suite_name=self._suite.name,
            model=self._suite.model,
            provider=self._suite.provider,
            case_results=list(case_results),
        )

    async def _run_case(self, case: TestCase) -> CaseResult:
        #（ 执行单个用例。
        #（ 一个用例 = 调一次被测 LLM + 调所有评委打分。
        #（
        #（ 流程：
        #（   1. 调被测 LLM，获取回复（受 Semaphore 控制）
        #（   2. 并发执行所有评委打分
        #（   3. 全部通过才算通过，返回 CaseResult

        logger.info("执行用例 '%s'", case.name)

        #（ ---- 步骤 1: 获取被测 LLM 的输出 ----）
        #（ async with self._semaphore 的意思是："申请一个并发名额"）
        #（ 如果当前有 5 个任务在跑，第 6 个会在这里等待，直到有任务完成释放名额）
        async with self._semaphore:
            #（ 把 TestInput 转成 OpenAI 格式）
            messages = case.input.to_openai_messages()

            #（ 调被测 LLM——这就是 Provider 的 complete() 方法）
            #（ 这一行就是"去问 LLM"，等它回答）
            actual_output = await self._test_provider.complete(
                messages=messages,
                model=self._suite.model,
            )

        #（ ---- 步骤 2: 所有评委并发打分 ----）
        #（ 为每个评委创建一个任务）
        eval_tasks = [
            self._run_evaluator(ev_config, case, actual_output)
            for ev_config in case.evaluators
        ]

        #（ 并发执行所有评委）
        #（ 注意：评委之间并发，但评委内部可能是串行的）
        eval_results = list(await asyncio.gather(*eval_tasks))

        #（ 一个用例通过 = 所有评委都通过）
        #（ 如果所有评委都 passed=True，all_passed = True）
        #（ 否则任何一个评委不通过 → all_passed = False）
        all_passed = all(r.passed for r in eval_results) if eval_results else True

        #（ 计算平均分）
        avg_score = (
            sum(r.score for r in eval_results) / len(eval_results)
            if eval_results
            else 0
        )

        logger.info(
            "用例 '%s' 完成 —— %s (score=%.2f, %d 个评委)",
            case.name,
            "PASS" if all_passed else "FAIL",
            avg_score,
            len(eval_results),
        )

        #（ 返回 CaseResult）
        return CaseResult(
            case_name=case.name,
            input=case.input,
            actual_output=actual_output,
            eval_results=eval_results,
            passed=all_passed,
        )

    async def _run_evaluator(
        self,
        ev_config,                #（ EvaluatorConfig：包含 type、params、threshold）
        case: TestCase,           #（ 测试用例）
        actual_output: str,       #（ 被测 LLM 的输出）
    ) -> EvalResult:
        #（ 执行单个评委。
        #（
        #（ 流程：
        #（   1. 从 evaluators 注册表找评委类（比如 "llm-judge" → LLMJudgeEvaluator）
        #（   2. 创建评委实例（如果构造函数需要 judge_provider/judge_model，自动注入）
        #（   3. 调评委的 evaluate() 方法打分
        #（   4. 返回 EvalResult

        try:
            #（ 从注册表找评委类）
            #（ 比如 ev_config.type = "llm-judge"）
            #（ get_evaluator_cls("llm-judge") → evaluators/__init__.py 的 get()）
            #（ → 从注册表找到 LLMJudgeEvaluator 类）
            ev_cls = get_evaluator_cls(ev_config.type)
        except KeyError:
            #（ 找不到评委 → 记录警告，返回一个"失败"的结果）
            logger.warning(
                "未知评委 '%s'（用例 '%s'）", ev_config.type, case.name
            )
            return EvalResult(
                evaluator_type=ev_config.type,
                score=0.0,
                passed=False,
                threshold=ev_config.threshold,
                reason=f"未知评委类型: {ev_config.type}",
            )

        #（ ---- 创建评委实例 ----）
        #（ 这里用了一个小技巧：inspect 检查评委的构造函数需要什么参数）
        #（ 如果构造函数需要 judge_provider，就传入评审 Provider）
        #（ 如果构造函数需要 judge_model，就传入评审模型名）
        #（ 这样 LLMJudgeEvaluator 和将来的普通评委都能用同一套逻辑创建）
        evaluator_kwargs: dict = {}
        if hasattr(ev_cls, "__init__"):
            sig = inspect.signature(ev_cls.__init__)
            if "judge_provider" in sig.parameters:
                evaluator_kwargs["judge_provider"] = self._judge_provider
            if "judge_model" in sig.parameters:
                evaluator_kwargs["judge_model"] = self._judge_model

        #（ 创建评委实例）
        evaluator = ev_cls(**evaluator_kwargs)

        try:
            #（ 调评委打分（也受 Semaphore 控制））
            #（ 因为评委内部也可能调 LLM API（LLM-as-Judge），所以要控制并发）
            async with self._semaphore:
                #（ 调评委的 evaluate() 方法）
                #（ 如果是 LLMJudgeEvaluator → 内部会调评审 LLM 的 complete()）
                raw = await evaluator.evaluate(case, actual_output)

            #（ 提取分数，确保在 0.0~1.0 之间）
            score = float(raw.get("score", 0.0))
            score = max(0.0, min(1.0, score))

            #（ 判断是否通过：score >= threshold）
            passed = score >= ev_config.threshold

            #（ 返回 EvalResult）
            return EvalResult(
                evaluator_type=ev_config.type,
                score=score,
                passed=passed,
                threshold=ev_config.threshold,
                reason=raw.get("reason", ""),
                details=raw.get("details", {}),
            )
        except Exception as exc:
            #（ 评委打分异常时的兜底）
            return EvalResult(
                evaluator_type=ev_config.type,
                score=0.0,
                passed=False,
                threshold=ev_config.threshold,
                reason=f"评委抛出异常: {exc}",
            )