"""测试: YAML 测试套件加载器。"""

import tempfile
from pathlib import Path

import pytest

from eval_harness.io.yaml_loader import load_suite


def test_load_minimal_suite():
    """最简套件: 一个用例 + 字符串简写输入。"""
    yaml_content = """\
suite: "最小测试"
model: "gpt-4o"
provider: "openai"
cases:
  - name: "你好"
    input: "Hello, world!"
    expected: "应友好回复"
    evaluators:
      - type: llm-judge
        params:
          rubric: "回复是否友好？"
        threshold: 0.5
"""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        f.write(yaml_content)
        tmp_path = f.name

    try:
        suite = load_suite(tmp_path)
        assert suite.name == "最小测试"
        assert suite.model == "gpt-4o"
        assert suite.provider == "openai"
        assert len(suite.cases) == 1

        case = suite.cases[0]
        assert case.name == "你好"
        assert len(case.input.messages) == 1
        assert case.input.messages[0].role == "user"
        assert case.input.messages[0].content == "Hello, world!"
        assert case.expected == "应友好回复"
        assert len(case.evaluators) == 1
        assert case.evaluators[0].type == "llm-judge"
        assert case.evaluators[0].threshold == 0.5
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def test_load_messages_input():
    """多轮对话输入（非简写字符串）。"""
    yaml_content = """\
suite: "多轮测试"
model: "gpt-4o"
provider: "openai"
cases:
  - name: "多轮"
    input:
      messages:
        - role: system
          content: "你是一个有帮助的助手。"
        - role: user
          content: "1+1 等于几？"
      context_docs:
        - "数学很有趣。"
    expected: "答案应为 2"
    evaluators: []
"""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        f.write(yaml_content)
        tmp_path = f.name

    try:
        suite = load_suite(tmp_path)
        case = suite.cases[0]
        assert len(case.input.messages) == 2
        assert case.input.messages[0].role == "system"
        assert case.input.messages[1].content == "1+1 等于几？"
        assert case.input.context_docs == ["数学很有趣。"]
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def test_load_missing_file():
    """不存在的文件应抛出 FileNotFoundError。"""
    with pytest.raises(FileNotFoundError, match="not found"):
        load_suite("/nonexistent/path/suite.yaml")


def test_load_missing_suite_key():
    """顶层缺少 'suite' 键应抛出 ValueError。"""
    yaml_content = "model: gpt-4o\ncases: []\n"
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        f.write(yaml_content)
        tmp_path = f.name

    try:
        with pytest.raises(ValueError, match="缺少必填顶层字段: 'suite'"):
            load_suite(tmp_path)
    finally:
        Path(tmp_path).unlink(missing_ok=True)
