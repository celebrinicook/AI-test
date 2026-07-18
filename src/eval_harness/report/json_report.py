"""Machine-readable evaluation report output."""

from __future__ import annotations

import json

from eval_harness.model.result import SuiteResult


def generate_json(result: SuiteResult) -> str:
    """Serialize a result using only JSON-safe Pydantic values."""
    return json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2)
