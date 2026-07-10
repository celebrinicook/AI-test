"""LLM-as-Judge evaluator.

Based on the G-Eval approach (Liu et al., 2023):
Uses an LLM to score another LLM's output against a rubric.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from eval_harness.providers.base import BaseProvider

from ..base import BaseEvaluator

if TYPE_CHECKING:
    from eval_harness.testcase.suite import TestCase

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
    """Uses a judge LLM to score another LLM's output against a rubric.

    This is the most flexible evaluator — it can assess any quality
    dimension as long as you can describe it in a rubric.
    """

    name = "llm-judge"
    description = (
        "LLM-as-a-Judge scoring using a rubric. "
        "Most flexible evaluator — define any quality criteria in natural language."
    )

    def __init__(
        self,
        judge_provider: BaseProvider,
        judge_model: str = "gpt-4o",
    ):
        self._provider = judge_provider
        self._judge_model = judge_model

    def evaluate(self, case: "TestCase", actual_output: str) -> dict:
        rubric = case.expected or "No specific rubric provided. Score based on general helpfulness and correctness."

        user_input = ""
        if case.input.messages:
            user_input = "\n".join(
                f"[{m.role}]: {m.content}" for m in case.input.messages
            )
        elif case.input.system:
            user_input = case.input.system

        if case.input.context_docs:
            user_input += "\n\n## Reference Documents\n" + "\n---\n".join(
                case.input.context_docs
            )

        prompt = JUDGE_PROMPT_TEMPLATE.format(
            user_input=user_input,
            expected=case.expected or rubric,
            actual_output=actual_output,
            rubric=rubric,
        )

        judge_response = self._provider.complete(
            messages=[{"role": "user", "content": prompt}],
            model=self._judge_model,
        )

        # Parse JSON from judge response
        import json
        import re

        # Try to extract JSON from the response (handle markdown code blocks)
        json_match = re.search(r"\{.*\}", judge_response, re.DOTALL)
        if not json_match:
            return {
                "score": 0.0,
                "reason": f"Judge failed to return valid JSON. Raw: {judge_response[:500]}",
                "details": {"raw_judge_response": judge_response},
            }

        try:
            parsed = json.loads(json_match.group(0))
            score = float(parsed.get("score", 0.0))
            # Clamp score to [0, 1]
            score = max(0.0, min(1.0, score))
            return {
                "score": score,
                "reason": parsed.get("reason", "No reason provided"),
                "details": {
                    "judge_model": self._judge_model,
                    "judge_prompt": prompt,
                    "raw_judge_response": judge_response,
                },
            }
        except (json.JSONDecodeError, ValueError) as e:
            return {
                "score": 0.0,
                "reason": f"Failed to parse judge JSON: {e}",
                "details": {"raw_judge_response": judge_response, "parse_error": str(e)},
            }
