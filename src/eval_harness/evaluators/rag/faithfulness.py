"""忠实度评委 —— 检测 LLM 回答是否基于检索文档（防幻觉）。

工作方式:
  1. 把 (检索文档 + LLM 回答) 发给评审 LLM
  2. 评审 LLM 逐条检查: 回答中的每个事实是否有文档依据
  3. 返回 score（有依据的比例）+ 不支持的事实列表

这是 RAG 系统评测的核心指标之一。
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING

from eval_harness.providers.base import BaseProvider

from ..base import BaseEvaluator

if TYPE_CHECKING:
    from eval_harness.model.suite import TestCase

# ---- 评审 prompt 模板 ----

FAITHFULNESS_PROMPT = """You are evaluating whether an LLM's answer is **faithful** to the provided reference documents.

## Reference Documents
{context_docs}

## LLM's Answer
{actual_output}

## Task
1. Break the LLM's answer into individual factual claims.
2. For each claim, determine if it is **supported** by the reference documents.
   - "Supported" means the documents contain the same fact, or it can be directly inferred.
   - "Unsupported" means the claim is NOT in the documents — it may be hallucinated or fabricated.
3. A trivial, safe response like "I don't know" with no factual claims counts as faithful (score=1.0).

## Output Format
Return ONLY a JSON object (no markdown, no extra text):
{{
  "score": <float between 0.0 and 1.0, where 1.0 = all claims are supported>,
  "reason": "<brief explanation>",
  "supported_claims": ["<claim 1>", "<claim 2>", ...],
  "unsupported_claims": ["<claim 3>", ...]
}}

Return ONLY valid JSON."""


class FaithfulnessEvaluator(BaseEvaluator):
    """忠实度评委: 检查 LLM 输出是否基于检索文档，而非编造。

    对比 llm-judge:
      - llm-judge: 通用评分，需要人手写 rubric
      - faithfulness: 专项检测，自动检查"有没有编造"，不需要 rubric

    依赖:
      - judge_provider: 评审所用的 LLM（由 Runner 自动注入）
      - case.input.context_docs: 作为"真实依据"的检索文档
    """

    name = "faithfulness"
    description = (
        "忠实度检测: 检查 LLM 回答中的每个事实是否有检索文档支持。"
        "专用于 RAG 系统评测，检测幻觉。"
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
        """异步检测忠实度。

        Args:
            case: 测试用例。必须包含 context_docs，否则无法检测。
            actual_output: 被测 LLM 的原始输出。

        Returns:
            {"score": float, "reason": str, "details": {...}}
        """
        # 没有检索文档时无法检测忠实度 → 跳过，给满分并说明原因
        if not case.input.context_docs:
            return {
                "score": 1.0,
                "reason": "未提供检索文档 (context_docs)，跳过忠实度检测",
                "details": {"skipped": True},
            }

        # 拼接检索文档
        context_text = "\n\n---\n\n".join(
            f"[Doc {i + 1}]: {doc}"
            for i, doc in enumerate(case.input.context_docs)
        )

        prompt = FAITHFULNESS_PROMPT.format(
            context_docs=context_text,
            actual_output=actual_output,
        )

        # 异步调用评审 LLM
        judge_response = await self._provider.complete(
            messages=[{"role": "user", "content": prompt}],
            model=self._judge_model,
        )

        # 解析 JSON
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
            score = max(0.0, min(1.0, score))

            unsupported = parsed.get("unsupported_claims", [])
            supported = parsed.get("supported_claims", [])

            return {
                "score": score,
                "reason": parsed.get("reason", "评审 LLM 未提供理由"),
                "details": {
                    "judge_model": self._judge_model,
                    "supported_claims": supported,
                    "unsupported_claims": unsupported,
                    "judge_prompt": prompt,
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
