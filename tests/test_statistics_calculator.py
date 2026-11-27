from datetime import datetime

from http_tester.models.request_config import HttpMethod
from http_tester.models.request_result import RequestResult
from http_tester.statistics.statistics_calculator import StatisticsCalculator


def make_result(
    sequence: int,
    duration: float,
    status: int | None,
    *,
    success: bool,
    cancelled: bool = False,
) -> RequestResult:
    now = datetime.now().astimezone()
    return RequestResult(
        sequence=sequence,
        repetition=1,
        started_at=now,
        finished_at=now,
        elapsed_ms=duration,
        method=HttpMethod.GET,
        url="http://localhost/",
        status_code=status,
        success=success,
        cancelled=cancelled,
    )


def test_calculates_counts_timings_and_distribution() -> None:
    results = [
        make_result(1, 10, 200, success=True),
        make_result(2, 20, 200, success=True),
        make_result(3, 30, 500, success=False),
        make_result(4, 5, None, success=False, cancelled=True),
    ]

    summary = StatisticsCalculator.calculate(
        results, planned=10, elapsed_seconds=2
    )

    assert summary.planned == 10
    assert summary.completed == 4
    assert summary.successful == 2
    assert summary.failed == 1
    assert summary.cancelled == 1
    assert summary.requests_per_second == 2
    assert summary.minimum_ms == 10
    assert summary.maximum_ms == 30
    assert summary.average_ms == 20
    assert summary.median_ms == 20
    assert summary.p90_ms == 28
    assert summary.status_distribution == {200: 2, 500: 1}

