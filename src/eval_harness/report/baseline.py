"""Baseline comparison used to turn quality regressions into CI failures."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field

from eval_harness.model.result import SuiteResult


class BaselineComparison(BaseModel):
    baseline_score: float = Field(ge=0.0, le=1.0)
    current_score: float = Field(ge=0.0, le=1.0)
    score_drop: float = Field(ge=0.0)
    max_score_drop: float = Field(ge=0.0)

    @property
    def passed(self) -> bool:
        return self.score_drop <= self.max_score_drop


def write_baseline(path: str | Path, result: SuiteResult) -> None:
    Path(path).write_text(
        json.dumps(
            {"suite_name": result.suite_name, "overall_score": result.overall_score}, indent=2
        ),
        encoding="utf-8",
    )


def compare_baseline(
    path: str | Path, result: SuiteResult, max_score_drop: float
) -> BaselineComparison:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    baseline_score = float(payload["overall_score"])
    return BaselineComparison(
        baseline_score=baseline_score,
        current_score=result.overall_score,
        score_drop=max(0.0, baseline_score - result.overall_score),
        max_score_drop=max_score_drop,
    )
