from __future__ import annotations

from typing import Any

from .contracts import BenchmarkSample
from .storage import SQLiteRepository


def savings(baseline: float | None, skill: float | None) -> float | None:
    if baseline is None or skill is None or baseline == 0:
        return None
    return 1 - skill / baseline


class BenchmarkRunner:
    def __init__(self, repository: SQLiteRepository):
        self.repository = repository

    def record(self, sample: BenchmarkSample) -> None:
        self.repository.save_benchmark(sample)

    def summarize(self, samples: list[BenchmarkSample]) -> dict[str, Any]:
        if not samples:
            return {
                "sample_count": 0,
                "token_savings": None,
                "cost_savings": None,
                "latency_savings": None,
                "correctness": None,
            }

        token_pairs = [
            (sample.baseline_tokens, sample.skill_tokens)
            for sample in samples
            if sample.baseline_tokens is not None and sample.skill_tokens is not None
        ]
        cost_pairs = [
            (sample.baseline_cost_usd, sample.skill_cost_usd)
            for sample in samples
            if sample.baseline_cost_usd is not None and sample.skill_cost_usd is not None
        ]
        latency_pairs = [
            (sample.baseline_latency_ms, sample.skill_latency_ms)
            for sample in samples
            if sample.baseline_latency_ms is not None and sample.skill_latency_ms is not None
        ]
        correctness = [
            sample.skill_correct for sample in samples if sample.skill_correct is not None
        ]
        return {
            "sample_count": len(samples),
            "token_savings": self._mean_savings(token_pairs),
            "cost_savings": self._mean_savings(cost_pairs),
            "latency_savings": self._mean_savings(latency_pairs),
            "correctness": (sum(correctness) / len(correctness) if correctness else None),
        }

    @staticmethod
    def _mean_savings(pairs: list[tuple[float, float]]) -> float | None:
        values = [savings(baseline, skill) for baseline, skill in pairs]
        values = [value for value in values if value is not None]
        return sum(values) / len(values) if values else None
