import asyncio
from datetime import datetime

from http_tester.models.request_config import HttpMethod, RequestConfig
from http_tester.models.request_result import RequestResult
from http_tester.models.test_config import TestConfig as ConcurrencyConfig
from http_tester.services.concurrent_test_runner import ConcurrentTestRunner


class FakeExecutor:
    def __init__(self, delay: float = 0.01) -> None:
        self.delay = delay
        self.active = 0
        self.maximum_active = 0
        self.starts: list[float] = []

    async def execute(
        self,
        _client: object,
        request: RequestConfig,
        *,
        sequence: int,
        repetition: int,
        test_id: str = "",
        test_name: str = "",
        case_id: str = "",
        case_name: str = "",
    ) -> RequestResult:
        loop = asyncio.get_running_loop()
        self.active += 1
        self.maximum_active = max(self.maximum_active, self.active)
        self.starts.append(loop.time())
        started = datetime.now().astimezone()
        try:
            await asyncio.sleep(self.delay)
        finally:
            self.active -= 1
        finished = datetime.now().astimezone()
        return RequestResult(
            sequence=sequence,
            repetition=repetition,
            started_at=started,
            finished_at=finished,
            elapsed_ms=self.delay * 1000,
            method=request.method,
            url=request.url,
            test_id=test_id,
            test_name=test_name or request.name,
            case_id=case_id,
            case_name=case_name,
            status_code=200,
            success=True,
        )


def request_config() -> RequestConfig:
    return RequestConfig(
        name="Runner",
        method=HttpMethod.GET,
        url="http://localhost/test",
    )


def test_regular_execution_respects_concurrency_and_repetitions() -> None:
    async def scenario() -> None:
        executor = FakeExecutor()
        published: list[RequestResult] = []
        runner = ConcurrentTestRunner(executor=executor, on_result=published.append)
        config = ConcurrencyConfig(
            total_requests=8,
            max_concurrency=3,
            repetitions=2,
        )

        results = await runner.run(request_config(), config)

        assert len(results) == 16
        assert len(published) == 16
        assert executor.maximum_active == 3
        assert {result.repetition for result in results} == {1, 2}
        assert {result.sequence for result in results} == set(range(1, 17))

    asyncio.run(scenario())


def test_simultaneous_execution_uses_concurrency_sized_waves() -> None:
    async def scenario() -> None:
        executor = FakeExecutor(delay=0.02)
        runner = ConcurrentTestRunner(executor=executor)
        config = ConcurrencyConfig(
            total_requests=7,
            max_concurrency=3,
            simultaneous_start=True,
        )

        results = await runner.run(request_config(), config)

        assert len(results) == 7
        assert executor.maximum_active == 3
        assert max(executor.starts[:3]) - min(executor.starts[:3]) < 0.01

    asyncio.run(scenario())


def test_cancel_marks_active_and_pending_requests() -> None:
    async def scenario() -> None:
        executor = FakeExecutor(delay=1)
        runner = ConcurrentTestRunner(executor=executor)
        config = ConcurrencyConfig(total_requests=20, max_concurrency=4)

        running = asyncio.create_task(runner.run(request_config(), config))
        await asyncio.sleep(0.03)
        runner.request_cancel()
        results = await asyncio.wait_for(running, timeout=1)

        assert len(results) == 20
        assert any(result.cancelled for result in results)
        assert runner.is_cancel_requested is True

    asyncio.run(scenario())


def test_continuous_execution_repeats_at_interval_until_cancelled() -> None:
    async def scenario() -> None:
        executor = FakeExecutor(delay=0.005)
        runner = ConcurrentTestRunner(executor=executor)
        config = ConcurrencyConfig(
            total_requests=1,
            max_concurrency=1,
            repeat_until_stopped=True,
            repetition_interval_ms=50,
        )

        running = asyncio.create_task(runner.run(request_config(), config))
        while len(executor.starts) < 3:
            await asyncio.sleep(0.005)
        runner.request_cancel()
        results = await asyncio.wait_for(running, timeout=0.5)

        assert len(results) >= 3
        assert [result.repetition for result in results[:3]] == [1, 2, 3]
        assert [result.sequence for result in results[:3]] == [1, 2, 3]
        assert executor.starts[1] - executor.starts[0] >= 0.045
        assert executor.starts[2] - executor.starts[1] >= 0.045
        assert runner.is_cancel_requested is True

    asyncio.run(scenario())
