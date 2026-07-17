"""JSON Schema 校验评委 —— 验证 LLM 输出是否为合法的 JSON 结构。

与传统 JSON Schema 校验器不同，这个评委:
  1. 先检测输出是不是合法 JSON
  2. 再检测 JSON 结构是否符合 schema
  3. schema 写在 YAML 的 evaluator params 里

不需要评审 LLM —— 纯 Python 规则校验。
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from ..base import BaseEvaluator

if TYPE_CHECKING:
    from eval_harness.model.suite import TestCase


class JSONSchemaEvaluator(BaseEvaluator):
    """JSON Schema 校验评委: 验证 LLM 的 JSON 输出是否合法且结构正确。

    适用于:
      - 要求 LLM 输出结构化 JSON 的场景
      - API 调用、函数调用、数据提取等

    与 llm-judge / faithfulness 不同:
      - 不需要评审 LLM，纯 Python 执行
      - 分数只能是 0 或 1（要么符合要么不符合）
      - 没有 threshold（严格校验）
    """

    name = "json-validator"
    description = (
        "JSON Schema 校验: 验证 LLM 输出是否为合法的 JSON 且符合 schema。"
        "不需要评审 LLM，纯规则校验。"
    )

    def __init__(self):
        # 不需要 judge_provider
        pass

    async def evaluate(self, case: "TestCase", actual_output: str) -> dict:
        """异步执行 JSON Schema 校验。

        Args:
            case: 测试用例。用 evaluator.params 中的 schema 做校验。
            actual_output: 被测 LLM 的 JSON 输出。

        Returns:
            {"score": float, "reason": str, "details": {...}}
        """
        # 从 evaluator 配置中获取 schema
        # YAML 写法:
        #   - type: json-validator
        #     params:
        #       schema:
        #         type: object
        #         required: [name, age]
        #         properties:
        #           name: {type: string}
        #           age: {type: number}
        schema = case.evaluators[0].params.get("schema", {}) if case.evaluators else {}

        # 1. 检查是否是合法 JSON
        try:
            parsed = json.loads(actual_output)
        except json.JSONDecodeError as e:
            return {
                "score": 0.0,
                "reason": f"输出不是合法 JSON: {e}",
                "details": {"raw_output": actual_output, "error": str(e)},
            }

        # 没有 schema → 只检查是否为合法 JSON
        if not schema:
            return {
                "score": 1.0,
                "reason": "输出是合法 JSON",
                "details": {"parsed": parsed},
            }

        # 2. 校验 JSON 结构
        violations: list[str] = []

        if isinstance(schema, dict):
            # 检查 type
            expected_type = schema.get("type")
            if expected_type and expected_type != "any":
                actual_type = type(parsed).__name__
                if expected_type == "object" and not isinstance(parsed, dict):
                    violations.append(f"期望类型为 object，实际为 {actual_type}")
                elif expected_type == "array" and not isinstance(parsed, list):
                    violations.append(f"期望类型为 array，实际为 {actual_type}")
                elif expected_type == "string" and not isinstance(parsed, str):
                    violations.append(f"期望类型为 string，实际为 {actual_type}")
                elif expected_type == "number" and not isinstance(parsed, (int, float)):
                    violations.append(f"期望类型为 number，实际为 {actual_type}")

            # 检查 object 的 required 字段
            if isinstance(parsed, dict):
                required = schema.get("required", [])
                for field in required:
                    if field not in parsed:
                        violations.append(f"缺少必填字段: '{field}'")

                # 检查属性类型
                properties = schema.get("properties", {})
                for field, field_schema in properties.items():
                    if field in parsed:
                        field_type = field_schema.get("type")
                        if field_type:
                            val = parsed[field]
                            if field_type == "string" and not isinstance(val, str):
                                violations.append(
                                    f"字段 '{field}' 期望类型 {field_type}，"
                                    f"实际 {type(val).__name__}"
                                )
                            elif field_type == "number" and not isinstance(val, (int, float)):
                                violations.append(
                                    f"字段 '{field}' 期望类型 {field_type}，"
                                    f"实际 {type(val).__name__}"
                                )
                            elif field_type == "boolean" and not isinstance(val, bool):
                                violations.append(
                                    f"字段 '{field}' 期望类型 {field_type}，"
                                    f"实际 {type(val).__name__}"
                                )

        score = 1.0 if not violations else 0.0
        reason = "JSON 结构完全符合 schema" if not violations else \
                 "JSON 结构不符合 schema: " + "; ".join(violations)

        return {
            "score": score,
            "reason": reason,
            "details": {
                "parsed": parsed,
                "schema": schema,
                "violations": violations,
            },
        }
