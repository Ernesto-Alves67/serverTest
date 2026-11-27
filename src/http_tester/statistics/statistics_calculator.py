from __future__ import annotations

from collections import Counter
from statistics import fmean, median

from http_tester.models.request_result import RequestResult
from http_tester.models.test_summary import TestSummary


class StatisticsCalculator:
    @staticmethod
    def calculate(
        results: list[RequestResult],
        *,
        planned: int | None,
        elapsed_seconds: float,
    ) -> TestSummary:
        completed = len(results)
        successful = sum(result.success for result in results)
        cancelled = sum(result.cancelled for result in results)
        failed = completed - successful - cancelled
        measured_durations = sorted(
            result.elapsed_ms for result in results if not result.cancelled
        )
        status_distribution = Counter(
            result.status_code
            for result in results
            if result.status_code is not None
        )

        if measured_durations:
            minimum_ms = measured_durations[0]
            maximum_ms = measured_durations[-1]
            average_ms = fmean(measured_durations)
            median_ms = median(measured_durations)
            p90_ms = StatisticsCalculator._percentile(measured_durations, 90)
            p95_ms = StatisticsCalculator._percentile(measured_durations, 95)
            p99_ms = StatisticsCalculator._percentile(measured_durations, 99)
        else:
            minimum_ms = maximum_ms = average_ms = median_ms = 0.0
            p90_ms = p95_ms = p99_ms = 0.0

        return TestSummary(
            planned=planned,
            completed=completed,
            successful=successful,
            failed=failed,
            cancelled=cancelled,
            requests_per_second=(
                completed / elapsed_seconds if elapsed_seconds > 0 else 0.0
            ),
            minimum_ms=minimum_ms,
            maximum_ms=maximum_ms,
            average_ms=average_ms,
            median_ms=median_ms,
            p90_ms=p90_ms,
            p95_ms=p95_ms,
            p99_ms=p99_ms,
            status_distribution=dict(sorted(status_distribution.items())),
        )

    @staticmethod
    def _percentile(values: list[float], percentile: float) -> float:
        if not values:
            return 0.0
        if len(values) == 1:
            return values[0]
        position = (len(values) - 1) * (percentile / 100)
        lower_index = int(position)
        upper_index = min(lower_index + 1, len(values) - 1)
        fraction = position - lower_index
        return values[lower_index] + (
            values[upper_index] - values[lower_index]
        ) * fraction
