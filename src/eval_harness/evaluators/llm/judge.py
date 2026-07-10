"""LLM-as-Judge 评委 —— 用一个 LLM 给另一个 LLM 的输出异步打分。

基于 G-Eval 方法 (Liu et al., 2023):
  评审 LLM + 评分标准 (rubric) → 返回 score + reason。

这是最灵活的评委：只要能用自然语言描述评分标准，它就能评。
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING

from eval_harness.providers.base import BaseProvider

from ..base import BaseEvaluator

if TYPE_CHECKING:
    from eval_harness.model.suite import TestCase

# ---- Judge 提示词模板 ----

JUDGE_PROMPT_TEMPLATE = """You are an expert evaluator for LLM outputs. Your job is to score the quality of a response.

## Task Description
The LLM was asked to respond to a user query. Evaluate whether the response meets the expectation.

## User Input
{user_input}

## Expected Behavior
{expected}

## Actual Response
{actual_output}

## Rubric
{rubric}

## Instructions
1. Read the user input, expected behavior, and actual response carefully.
2. Score the actual response on how well it meets the expected behavior, using the rubric.
3. Return your evaluation as a JSON object with these keys:
   - "score": float between 0.0 and 1.0
   - "reason": string explaining the score

Return ONLY valid JSON, no other text."""


class LLMJudgeEvaluator(BaseEvaluator):
    """LLM-as-Judge: 用一个评审 LLM 给被测 LLM 的输出评分。

    工作流程:
      1. 把 (输入 + 期望标准 + 实际输出 + 评分标准) 拼成一份 prompt
      2. 异步发给评审 LLM
      3. 解析评审 LLM 返回的 JSON → {score, reason}
    """

    name = "llm-judge"
    description = (
        "LLM-as-a-Judge: 由评审 LLM 根据评分标准 (rubric) 打分。"
        "最灵活的评委 —— 任何质量维度只要能用自然语言描述就能评。"
    )

    def __init__(
        self,
        judge_provider: BaseProvider,
        judge_model: str = "gpt-4o",
    ):
        """初始化。

        Args:
            judge_provider: 评审所用的 LLM Provider 实例。
            judge_model: 评审所用模型名称。
        """
        self._provider = judge_provider
        self._judge_model = judge_model

    async def evaluate(self, case: "TestCase", actual_output: str) -> dict:
        """异步执行评分。

        Args:
            case: 包含 input、expected 的测试用例。
            actual_output: 被测 LLM 的原始输出。

        Returns:
            {"score": float, "reason": str, "details": {...}}
        """
        # 评分标准: 优先用 expected 字段内容
        rubric = case.expected or "未指定评分标准，请根据通用质量（有帮助、准确）评分。"

        # 拼接用户输入（含参考文档）
        user_input = ""
        if case.input.messages:
            user_input = "\n".join(
                f"[{m.role}]: {m.content}" for m in case.input.messages
            )
        elif case.input.system:
            user_input = case.input.system

        if case.input.context_docs:
            user_input += "\n\n## 参考文档\n" + "\n---\n".join(
                case.input.context_docs
            )

        # 构造评审 prompt
        prompt = JUDGE_PROMPT_TEMPLATE.format(
            user_input=user_input,
            expected=case.expected or rubric,
            actual_output=actual_output,
            rubric=rubric,
        )

        # 异步调用评审 LLM
        judge_response = await self._provider.complete(
            messages=[{"role": "user", "content": prompt}],
            model=self._judge_model,
        )

        # 解析 JSON（兼容 markdown 代码块包裹的情况）
        json_match = re.search(r"\{.*\}", judge_response, re.DOTALL)
        if not json_match:
            return {
                "score": 0.0,
                "reason": f"评审 LLM 未返回有效 JSON。原始回复前 500 字符: {judge_response[:500]}",
                "details": {"raw_judge_response": judge_response},
            }

        try:
            parsed = json.loads(json_match.group(0))
            score = float(parsed.get("score", 0.0))
            score = max(0.0, min(1.0, score))  # 钳制到 [0, 1]
            return {
                "score": score,
                "reason": parsed.get("reason", "评审 LLM 未提供理由"),
                "details": {
                    "judge_model": self._judge_model,
                    "judge_prompt": prompt,
                    "raw_judge_response": judge_response,
                },
            }
        except (json.JSONDecodeError, ValueError) as e:
            return {
                "score": 0.0,
                "reason": f"解析评审 LLM 返回的 JSON 失败: {e}",
                "details": {
                    "raw_judge_response": judge_response,
                    "parse_error": str(e),
                },
            }
