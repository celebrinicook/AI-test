#（============================================================================
#（  evaluators/llm/judge.py  ——  "具体评委"：用另一个 LLM 来打分
#（  
#（  base.py 是"评委设计图"（规定要有 evaluate 方法），
#（  本文件是"具体评委"——LLM-as-Judge（用 LLM 当评委）。
#（  
#（  核心思路：
#（    你不是要判断"这个回答好不好"吗？
#（    我直接再问另一个 LLM（叫"评审 LLM"），让它来打分。
#（    
#（    具体做法：
#（      1. 把"用户问题 + 正确答案 + 实际回答 + 评分标准"拼成一个 prompt
#（      2. 发给评审 LLM
#（      3. 评审 LLM 返回一个 JSON：{"score": 0.85, "reason": "..."}
#（      4. 解析这个 JSON，返回给 engine/runner.py
#（  
#（  关键理解：评委内部又调了一次 Provider！
#（    LLMJudgeEvaluator 的 evaluate() 方法里，调了 self._provider.complete()。
#（    这个 _provider 是"评审用的 LLM"，和"被测 LLM"可以是不同的模型。
#（    你用 gpt-4o 测试，可以用 gpt-4o-mini 来评审——省钱。
#（
#（  谁依赖这个文件？
#（    evaluators/__init__.py  —— 把它注册到注册表
#（============================================================================）

"""LLM-as-Judge 评委 —— 用一个 LLM 给另一个 LLM 的输出异步打分。

基于 G-Eval 方法 (Liu et al., 2023):
  评审 LLM + 评分标准 (rubric) → 返回 score + reason。

这是最灵活的评委：只要能用自然语言描述评分标准，它就能评。
"""

from __future__ import annotations

import json  #（ 用来解析评审 LLM 返回的 JSON）
import re    #（ 用来从回复中提取 JSON（有时候 LLM 会多输出一些文字））
from typing import TYPE_CHECKING

#（ 导入 BaseProvider，因为我们要用 Provider 来调评审 LLM）
from eval_harness.providers.base import BaseProvider

#（ 导入 BaseEvaluator，因为我们要实现它的 evaluate() 方法）
from ..base import BaseEvaluator

if TYPE_CHECKING:
    from eval_harness.model.suite import TestCase

#（ ---- Judge 提示词模板 ----）
#（ 这就是发给评审 LLM 的 prompt。
#（ 模板中的 {user_input}、{expected} 等会被替换成实际内容。
#（ 评审 LLM 根据这个 prompt 来打分。）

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
    #（ LLM-as-Judge: 用一个评审 LLM 给被测 LLM 的输出评分。
    #（ 
    #（ 这是目前最灵活的评委——任何质量维度（准确性、友好度、专业性...）
    #（ 只要你能用自然语言写出评分标准，它就能评。
    #（ 
    #（ 但注意：它自己也要调 LLM，所以有成本。而且评审的 LLM 也可能犯错。）

    name = "llm-judge"
    description = (
        "LLM-as-a-Judge: 由评审 LLM 根据评分标准 (rubric) 打分。"
        "最灵活的评委 —— 任何质量维度只要能用自然语言描述就能评。"
    )

    def __init__(
        self,
        judge_provider: BaseProvider,  #（ 评审用的 LLM Provider）
        judge_model: str = "gpt-4o",   #（ 评审用的模型名）
    ):
        #（ 保存评审 Provider 和模型名）
        self._provider = judge_provider
        self._judge_model = judge_model

    async def evaluate(self, case: "TestCase", actual_output: str) -> dict:
        #（ 这是评委的核心方法。
        #（ 输入：用例（含问题、期望） + 被测 LLM 的输出
        #（ 输出：{"score": 0.85, "reason": "回答准确且友好"}）

        #（ 第 1 步：确定评分标准（rubric））
        #（ 优先用用例里的 expected 字段，如果没有就用默认描述）
        rubric = case.expected or "未指定评分标准，请根据通用质量（有帮助、准确）评分。"

        #（ 第 2 步：拼接用户输入）
        #（ 把多轮对话、系统提示词、参考文档都拼成一段文本）
        user_input = ""
        if case.input.messages:
            #（ 遍历所有消息，拼成 [user]: 你好 这样的格式）
            user_input = "\n".join(
                f"[{m.role}]: {m.content}" for m in case.input.messages
            )
        elif case.input.system:
            user_input = case.input.system

        #（ 如果有 RAG 参考文档，也加进去）
        if case.input.context_docs:
            user_input += "\n\n## 参考文档\n" + "\n---\n".join(
                case.input.context_docs
            )

        #（ 第 3 步：用模板生成评审 prompt）
        #（ 把用户输入、期望、实际输出、评分标准填进去）
        prompt = JUDGE_PROMPT_TEMPLATE.format(
            user_input=user_input,
            expected=case.expected or rubric,
            actual_output=actual_output,
            rubric=rubric,
        )

        #（ 第 4 步：调评审 LLM 来打分）
        #（ 注意：这里又调了 Provider 的 complete() 方法！）
        #（ 但这次调的是"评审 LLM"，不是"被测 LLM"）
        judge_response = await self._provider.complete(
            messages=[{"role": "user", "content": prompt}],
            model=self._judge_model,
        )

        #（ 第 5 步：解析评审 LLM 返回的 JSON）
        #（ 有时候 LLM 会返回 ```json {...} ``` 这样的 markdown 格式）
        #（ 所以我们需要用正则提取 {} 里的内容）
        json_match = re.search(r"\{.*\}", judge_response, re.DOTALL)
        if not json_match:
            #（ 如果找不到 JSON，说明评审 LLM 没按格式回复）
            return {
                "score": 0.0,
                "reason": f"评审 LLM 未返回有效 JSON。原始回复前 500 字符: {judge_response[:500]}",
                "details": {"raw_judge_response": judge_response},
            }

        try:
            #（ 解析 JSON）
            parsed = json.loads(json_match.group(0))
            
            #（ 提取分数，转成 float）
            score = float(parsed.get("score", 0.0))
            
            #（ 确保分数在 0.0~1.0 之间）
            score = max(0.0, min(1.0, score))
            
            #（ 返回结果）
            return {
                "score": score,
                "reason": parsed.get("reason", "评审 LLM 未提供理由"),
                "details": {
                    "judge_model": self._judge_model,
                    "judge_prompt": prompt,           #（ 记录评审 prompt，方便调试）
                    "raw_judge_response": judge_response,  #（ 记录原始回复，方便调试）
                },
            }
        except (json.JSONDecodeError, ValueError) as e:
            #（ JSON 解析失败时的兜底）
            return {
                "score": 0.0,
                "reason": f"解析评审 LLM 返回的 JSON 失败: {e}",
                "details": {
                    "raw_judge_response": judge_response,
                    "parse_error": str(e),
                },
            }