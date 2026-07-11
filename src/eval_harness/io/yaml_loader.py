#（============================================================================
#（  io/yaml_loader.py  ——  "配菜师傅"：把 YAML 文件变成 Python 对象
#（  
#（  用户写了一个 YAML 文件（菜谱），
#（  本文件负责把 YAML 文件读进来，组装成 TestSuite 对象（做好的菜）。
#（  
#（  为什么需要这个文件？
#（    YAML 是文本格式，程序不能直接拿 YAML 工作。
#（    必须先把 YAML 的内容读出来，然后按照 model/suite.py 的定义，
#（    组装成 TestSuite（里面包含 TestCase、TestInput 等）。
#（    
#（    这个文件就是"把 YAML → Pydantic 对象"的转换器。
#（  
#（  谁调用这个文件？
#（    cli/cmd_run.py  —— 用户敲 eval-harness run 时，先调 load_suite() 加载 YAML
#（  
#（  输出是什么？
#（    TestSuite 对象 —— 后面 engine/runner.py 就靠这个对象工作。
#（============================================================================）

"""YAML 测试套件加载器。

读取 YAML 文件 → 解析 → 组装成 TestSuite 对象返回。
"""

from __future__ import annotations

from pathlib import Path

import yaml  #（ Python 的 YAML 解析库）

#（ 导入 model/suite.py 里的所有数据模型类）
from eval_harness.model.suite import (
    EvaluatorConfig,
    Message,
    TestCase,
    TestInput,
    TestSuite,
)


def load_suite(path: str | Path) -> TestSuite:
    #（ 这个函数是整个项目的"入口数据源"。
    #（ 用户敲了 eval-harness run xxx.yaml 后，第一个调的就是这个函数。
    #（ 它把 YAML 文件读出来，变成 TestSuite 对象，后面所有模块都基于这个对象工作。
    #（
    #（ 输入：YAML 文件路径（字符串或 Path 对象）
    #（ 输出：TestSuite 对象（定义在 model/suite.py 里）

    #（ 把路径转成 Path 对象（方便检查文件是否存在））
    file_path = Path(path)
    
    #（ 如果文件不存在，报错）
    if not file_path.exists():
        raise FileNotFoundError(f"测试套件文件不存在: {file_path}")

    #（ 打开 YAML 文件，用 yaml.safe_load() 解析）
    #（ safe_load 是安全的 YAML 解析器，不会执行 YAML 里的恶意代码）
    with open(file_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    #（ 检查 YAML 的顶层是不是一个字典（必须是 {} 形式））
    if not isinstance(raw, dict):
        raise ValueError(
            f"顶层必须是 YAML 字典，实际类型: {type(raw).__name__}"
        )

    #（ 检查是否有 'suite' 这个必填字段）
    if "suite" not in raw:
        raise ValueError("缺少必填顶层字段: 'suite'")

    #（ ---- 读取顶层字段 ----）
    suite_name = str(raw["suite"])         #（ 套件名）
    model = str(raw.get("model", ""))      #（ 模型名，默认为空）
    provider = str(raw.get("provider", "openai"))  #（ Provider，默认 openai）
    description = str(raw.get("description", ""))  #（ 描述，默认为空）

    #（ ---- 逐个解析用例 ----）
    cases: list[TestCase] = []
    for i, case_raw in enumerate(raw.get("cases", [])):
        #（ cases 应该是列表，每一项是一个字典）
        if not isinstance(case_raw, dict):
            raise ValueError(
                f"cases[{i}]: 必须是字典，实际类型: {type(case_raw).__name__}"
            )

        #（ ---- 解析 input（输入）----）
        #（ YAML 中 input 有两种写法：）
        #（   简写：input: "你好"  → 直接给一个字符串）
        #（   完整：input: { messages: [...], system: "...", context_docs: [...] }）
        input_raw = case_raw.get("input", {})
        
        if isinstance(input_raw, str):
            #（ 简写模式：纯字符串 → 自动变成一条 user 消息）
            messages = [Message(role="user", content=input_raw)]
            system = None
            context_docs: list[str] = []
        elif isinstance(input_raw, dict):
            #（ 完整模式：messages 列表）
            msgs_raw = input_raw.get("messages", [])
            messages = [
                Message(role=m["role"], content=m["content"]) for m in msgs_raw
            ]
            system = input_raw.get("system")
            context_docs = input_raw.get("context_docs", [])
        else:
            raise ValueError(f"cases[{i}]: 'input' 必须是字符串或字典")

        #（ 组装 TestInput 对象）
        test_input = TestInput(
            messages=messages,
            system=system,
            context_docs=context_docs,
        )

        #（ ---- 解析 evaluators（评委列表）----）
        evaluators: list[EvaluatorConfig] = []
        for j, ev_raw in enumerate(case_raw.get("evaluators", [])):
            #（ 每个 evaluator 必须是一个字典）
            if not isinstance(ev_raw, dict):
                raise ValueError(
                    f"cases[{i}]: evaluator[{j}] 必须是字典，"
                    f"实际类型: {type(ev_raw).__name__}"
                )
            
            #（ 组装 EvaluatorConfig 对象）
            evaluators.append(
                EvaluatorConfig(
                    type=str(ev_raw["type"]),          #（ 评委类型，如 "llm-judge"）
                    params=ev_raw.get("params", {}),    #（ 评委参数）
                    threshold=float(ev_raw.get("threshold", 0.5)),  #（ 及格线，默认 0.5）
                )
            )

        #（ 组装 TestCase 对象，加入 cases 列表）
        cases.append(
            TestCase(
                name=str(case_raw.get("name", f"case-{i}")),  #（ 用例名，默认 case-0）
                input=test_input,
                expected=str(case_raw.get("expected", "")),    #（ 期望输出）
                evaluators=evaluators,
            )
        )

    #（ 最后，组装 TestSuite，返回）
    return TestSuite(
        name=suite_name,
        description=description,
        model=model,
        provider=provider,
        cases=cases,
    )