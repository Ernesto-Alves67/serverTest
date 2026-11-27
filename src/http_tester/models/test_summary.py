from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class TestSummary:
    planned: int | None = 0
    completed: int = 0
    successful: int = 0
    failed: int = 0
    cancelled: int = 0
    requests_per_second: float = 0.0
    minimum_ms: float = 0.0
    maximum_ms: float = 0.0
    average_ms: float = 0.0
    median_ms: float = 0.0
    p90_ms: float = 0.0
    p95_ms: float = 0.0
    p99_ms: float = 0.0
    status_distribution: dict[int, int] = field(default_factory=dict)
