"""Evaluation report generators."""

from .baseline import BaselineComparison, compare_baseline, write_baseline
from .json_report import generate_json
from .junit import generate_junit_xml
from .markdown import generate_markdown

__all__ = [
    "BaselineComparison",
    "compare_baseline",
    "generate_json",
    "generate_junit_xml",
    "generate_markdown",
    "write_baseline",
]
