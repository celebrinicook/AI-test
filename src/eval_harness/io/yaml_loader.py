"""YAML 测试套件加载器。

读取 YAML 文件 → 解析 → 组装成 TestSuite 对象返回。
"""

from __future__ import annotations

from pathlib import Path

import yaml

from eval_harness.model.suite import (
    EvaluatorConfig,
    Message,
    TestCase,
    TestInput,
    TestSuite,
)


def load_suite(path: str | Path) -> TestSuite:
    """从 YAML 文件加载测试套件。

    Args:
        path: YAML 文件路径。

    Returns:
        解析后的 TestSuite 对象。

    Raises:
        FileNotFoundError: 文件不存在。
        ValueError: YAML 格式不合法或缺少必填字段。
    """
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Test suite file not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    if not isinstance(raw, dict):
        raise ValueError(
            f"顶层必须是 YAML 字典，实际类型: {type(raw).__name__}"
        )

    if "suite" not in raw:
        raise ValueError("缺少必填顶层字段: 'suite'")

    suite_name = str(raw["suite"])
    model = str(raw.get("model", ""))
    provider = str(raw.get("provider", "openai"))
    description = str(raw.get("description", ""))

    cases: list[TestCase] = []
    for i, case_raw in enumerate(raw.get("cases", [])):
        if not isinstance(case_raw, dict):
            raise ValueError(
                f"cases[{i}]: 必须是字典，实际类型: {type(case_raw).__name__}"
            )

        # ---- 解析 input ----
        input_raw = case_raw.get("input", {})
        if isinstance(input_raw, str):
            # 简写: 纯字符串 → 单条 user 消息
            messages = [Message(role="user", content=input_raw)]
            system = None
            context_docs: list[str] = []
        elif isinstance(input_raw, dict):
            msgs_raw = input_raw.get("messages", [])
            messages = [
                Message(role=m["role"], content=m["content"]) for m in msgs_raw
            ]
            system = input_raw.get("system")
            context_docs = input_raw.get("context_docs", [])
        else:
            raise ValueError(f"cases[{i}]: 'input' 必须是字符串或字典")

        test_input = TestInput(
            messages=messages,
            system=system,
            context_docs=context_docs,
        )

        # ---- 解析 evaluators ----
        evaluators: list[EvaluatorConfig] = []
        for j, ev_raw in enumerate(case_raw.get("evaluators", [])):
            if not isinstance(ev_raw, dict):
                raise ValueError(
                    f"cases[{i}]: evaluator[{j}] 必须是字典，"
                    f"实际类型: {type(ev_raw).__name__}"
                )
            evaluators.append(
                EvaluatorConfig(
                    type=str(ev_raw["type"]),
                    params=ev_raw.get("params", {}),
                    threshold=float(ev_raw.get("threshold", 0.5)),
                )
            )

        cases.append(
            TestCase(
                name=str(case_raw.get("name", f"case-{i}")),
                input=test_input,
                expected=str(case_raw.get("expected", "")),
                evaluators=evaluators,
            )
        )

    return TestSuite(
        name=suite_name,
        description=description,
        model=model,
        provider=provider,
        cases=cases,
    )
