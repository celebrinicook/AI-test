"""Tests for YAML test suite loader."""

import tempfile
from pathlib import Path

import pytest

from eval_harness.testcase.loader import load_suite


def test_load_minimal_suite():
    """A minimal suite with one case and shorthand string input."""
    yaml_content = """\
suite: "Minimal Test"
model: "gpt-4o"
provider: "openai"
cases:
  - name: "hello"
    input: "Hello, world!"
    expected: "A friendly greeting"
    evaluators:
      - type: llm-judge
        params:
          rubric: "Is the response friendly?"
        threshold: 0.5
"""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        f.write(yaml_content)
        tmp_path = f.name

    try:
        suite = load_suite(tmp_path)
        assert suite.name == "Minimal Test"
        assert suite.model == "gpt-4o"
        assert suite.provider == "openai"
        assert len(suite.cases) == 1

        case = suite.cases[0]
        assert case.name == "hello"
        assert len(case.input.messages) == 1
        assert case.input.messages[0].role == "user"
        assert case.input.messages[0].content == "Hello, world!"
        assert case.expected == "A friendly greeting"
        assert len(case.evaluators) == 1
        assert case.evaluators[0].type == "llm-judge"
        assert case.evaluators[0].threshold == 0.5
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def test_load_messages_input():
    """Input as a list of messages (not shorthand string)."""
    yaml_content = """\
suite: "Messages Test"
model: "gpt-4o"
provider: "openai"
cases:
  - name: "multi-turn"
    input:
      messages:
        - role: system
          content: "You are a helpful assistant."
        - role: user
          content: "What is 2+2?"
      context_docs:
        - "Math is fun."
    expected: "The answer should be 4"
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
        assert case.input.messages[1].content == "What is 2+2?"
        assert case.input.context_docs == ["Math is fun."]
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def test_load_missing_file():
    """Loading a nonexistent file should raise FileNotFoundError."""
    with pytest.raises(FileNotFoundError, match="not found"):
        load_suite("/nonexistent/path/suite.yaml")


def test_load_missing_suite_key():
    """YAML without 'suite' key should raise ValueError."""
    yaml_content = "model: gpt-4o\ncases: []\n"
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        f.write(yaml_content)
        tmp_path = f.name

    try:
        with pytest.raises(ValueError, match="Missing required top-level key: 'suite'"):
            load_suite(tmp_path)
    finally:
        Path(tmp_path).unlink(missing_ok=True)
