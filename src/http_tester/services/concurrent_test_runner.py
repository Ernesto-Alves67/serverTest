from __future__ import annotations

import asyncio
import threading
from collections.abc import Awaitable, Callable, Sequence
from datetime import datetime
from time import perf_counter

import httpx

from http_tester.models.request_config import RequestConfig
from http_tester.models.request_case import RequestCase
from http_tester.models.request_result import RequestResult
from http_tester.models.test_config import TestConfig
from http_tester.services.http_executor import HttpExecutor

ResultCallback = Callable[[RequestResult], None]
StartHook = Callable[[], Awaitable[None]]


class _StartPacer:
    def __init__(self, interval_seconds: float) -> None:
        self._interval_seconds = interval_seconds
        self._next_start = 0.0
        self._lock = asyncio.Lock()

    async def wait_turn(self) -> None:
        if self._interval_seconds <= 0:
            return
        loop = asyncio.get_running_loop()
        async with self._lock:
            now = loop.time()
            delay = max(0.0, self._next_start - now)
            if delay:
                await asyncio.sleep(delay)
            now = loop.time()
            self._next_start = max(self._next_start, now) + self._interval_seconds


class ConcurrentTestRunner:
    """Orquestra repeticoes, concorrencia, barreiras e cancelamento."""

    def __init__(
        self,
        executor: HttpExecutor | None = None,
        on_result: ResultCallback | None = None,
    ) -> None:
        self._executor = executor or HttpExecutor()
        self._on_result = on_result
        self._cancel_requested = threading.Event()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._async_cancel_event: asyncio.Event | None = None
        self._active_tasks: set[asyncio.Task[RequestResult]] = set()

    @property
    def is_cancel_requested(self) -> bool:
        return self._cancel_requested.is_set()

    def request_cancel(self) -> None:
        """Pode ser chamado com seguranca a partir da thread da interface."""
        self._cancel_requested.set()
        loop = self._loop
        if loop is not None and loop.is_running():
            loop.call_soon_threadsafe(self._cancel_from_loop)

    async def run(
        self,
        request: RequestConfig,
        test: TestConfig,
        *,
        test_id: str = "",
        test_name: str = "",
        before_start: StartHook | None = None,
        request_cases: Sequence[RequestCase] | None = None,
    ) -> list[RequestResult]:
        self._loop = asyncio.get_running_loop()
        self._async_cancel_event = asyncio.Event()
        if self._cancel_requested.is_set():
            self._async_cancel_event.set()

        results: list[RequestResult] = []
        cases: tuple[RequestCase | None, ...] = (
            tuple(request_cases)
            if request_cases is not None
            else (None,) * test.total_requests
        )
        if len(cases) != test.total_requests:
            raise ValueError("O total de requisições deve ser igual ao número de casos.")
        limits = httpx.Limits(
            max_connections=test.max_concurrency,
            max_keepalive_connections=test.max_concurrency,
        )

        try:
            async with httpx.AsyncClient(
                follow_redirects=False,
                limits=limits,
            ) as client:
                if before_start is not None:
                    await before_start()
                repetition = 1
                while test.repeat_until_stopped or repetition <= test.repetitions:
                    if self.is_cancel_requested:
                        break
                    first_sequence = (repetition - 1) * test.total_requests + 1
                    if test.simultaneous_start:
                        run_repetition = self._run_simultaneous_repetition
                    else:
                        run_repetition = self._run_regular_repetition

                    repetition_results = await run_repetition(
                        client,
                        request,
                        test,
                        repetition,
                        first_sequence,
                        test_id,
                        test_name,
                        cases,
                    )
                    results.extend(repetition_results)
                    if self.is_cancel_requested:
                        break
                    has_next_repetition = (
                        test.repeat_until_stopped or repetition < test.repetitions
                    )
                    if has_next_repetition and test.repetition_interval_ms > 0:
                        await self._wait_or_cancel(
                            test.repetition_interval_ms / 1000
                        )
                    repetition += 1
        finally:
            self._active_tasks.clear()
            self._async_cancel_event = None
            self._loop = None

        return results

    async def _run_regular_repetition(
        self,
        client: httpx.AsyncClient,
        request: RequestConfig,
        test: TestConfig,
        repetition: int,
        first_sequence: int,
        test_id: str,
        test_name: str,
        cases: tuple[RequestCase | None, ...],
    ) -> list[RequestResult]:
        semaphore = asyncio.Semaphore(test.max_concurrency)
        pacer = _StartPacer(test.interval_ms / 1000)

        async def execute_with_concurrency_limit(
            sequence: int,
            request_case: RequestCase | None,
        ) -> RequestResult:
            scheduled_at = datetime.now().astimezone()
            scheduled_counter = perf_counter()
            effective_request = (
                request_case.materialize(request) if request_case is not None else request
            )
            try:
                async with semaphore:
                    if self.is_cancel_requested:
                        raise asyncio.CancelledError
                    await pacer.wait_turn()
                    if self.is_cancel_requested:
                        raise asyncio.CancelledError
                    result = await self._executor.execute(
                        client,
                        effective_request,
                        sequence=sequence,
                        repetition=repetition,
                        test_id=test_id,
                        test_name=test_name or request.name,
                        case_id=request_case.id if request_case is not None else "",
                        case_name=request_case.name if request_case is not None else "",
                    )
            except asyncio.CancelledError:
                result = self._cancelled_result(
                    effective_request,
                    sequence,
                    repetition,
                    scheduled_at,
                    scheduled_counter,
                    test_id,
                    test_name or request.name,
                    request_case.id if request_case is not None else "",
                    request_case.name if request_case is not None else "",
                )
            self._publish(result)
            return result

        tasks = [
            asyncio.create_task(
                execute_with_concurrency_limit(first_sequence + offset, request_case)
            )
            for offset, request_case in enumerate(cases)
        ]
        return await self._collect_tasks(tasks)

    async def _run_simultaneous_repetition(
        self,
        client: httpx.AsyncClient,
        request: RequestConfig,
        test: TestConfig,
        repetition: int,
        first_sequence: int,
        test_id: str,
        test_name: str,
        cases: tuple[RequestCase | None, ...],
    ) -> list[RequestResult]:
        results: list[RequestResult] = []
        for wave_start in range(0, test.total_requests, test.max_concurrency):
            if self.is_cancel_requested:
                break
            wave_size = min(
                test.max_concurrency,
                test.total_requests - wave_start,
            )
            wave_cases = cases[wave_start : wave_start + wave_size]
            wave_results = await self._run_simultaneous_wave(
                client,
                request,
                repetition,
                first_sequence + wave_start,
                test_id,
                test_name,
                wave_cases,
            )
            results.extend(wave_results)

            if (
                test.interval_ms > 0
                and wave_start + wave_size < test.total_requests
                and not self.is_cancel_requested
            ):
                await self._wait_or_cancel(test.interval_ms / 1000)

        return results

    async def _run_simultaneous_wave(
        self,
        client: httpx.AsyncClient,
        request: RequestConfig,
        repetition: int,
        first_sequence: int,
        test_id: str,
        test_name: str,
        cases: tuple[RequestCase | None, ...],
    ) -> list[RequestResult]:
        gate = asyncio.Event()
        ready_lock = asyncio.Lock()
        ready_count = 0
        wave_size = len(cases)

        async def execute_after_wave_start(
            sequence: int,
            request_case: RequestCase | None,
        ) -> RequestResult:
            nonlocal ready_count
            scheduled_at = datetime.now().astimezone()
            scheduled_counter = perf_counter()
            effective_request = (
                request_case.materialize(request) if request_case is not None else request
            )
            try:
                async with ready_lock:
                    ready_count += 1
                    if ready_count == wave_size:
                        gate.set()
                await gate.wait()
                if self.is_cancel_requested:
                    raise asyncio.CancelledError
                result = await self._executor.execute(
                    client,
                    effective_request,
                    sequence=sequence,
                    repetition=repetition,
                    test_id=test_id,
                    test_name=test_name or request.name,
                    case_id=request_case.id if request_case is not None else "",
                    case_name=request_case.name if request_case is not None else "",
                )
            except asyncio.CancelledError:
                result = self._cancelled_result(
                    effective_request,
                    sequence,
                    repetition,
                    scheduled_at,
                    scheduled_counter,
                    test_id,
                    test_name or request.name,
                    request_case.id if request_case is not None else "",
                    request_case.name if request_case is not None else "",
                )
            self._publish(result)
            return result

        tasks = [
            asyncio.create_task(
                execute_after_wave_start(first_sequence + offset, request_case)
            )
            for offset, request_case in enumerate(cases)
        ]
        return await self._collect_tasks(tasks)

    async def _collect_tasks(
        self,
        tasks: list[asyncio.Task[RequestResult]],
    ) -> list[RequestResult]:
        self._active_tasks.update(tasks)
        try:
            return await asyncio.gather(*tasks)
        finally:
            self._active_tasks.difference_update(tasks)

    def _publish(self, result: RequestResult) -> None:
        if self._on_result is not None:
            self._on_result(result)

    async def _wait_or_cancel(self, seconds: float) -> None:
        cancel_event = self._async_cancel_event
        if cancel_event is None:
            return
        try:
            await asyncio.wait_for(cancel_event.wait(), timeout=seconds)
        except TimeoutError:
            pass

    def _cancel_from_loop(self) -> None:
        if self._async_cancel_event is not None:
            self._async_cancel_event.set()
        # Da uma passagem do event loop para que corrotinas recem-criadas
        # entrem no bloco que converte CancelledError em RequestResult.
        if self._loop is not None:
            self._loop.call_soon(self._cancel_active_tasks)

    def _cancel_active_tasks(self) -> None:
        for task in tuple(self._active_tasks):
            task.cancel()

    @staticmethod
    def _cancelled_result(
        request: RequestConfig,
        sequence: int,
        repetition: int,
        started_at: datetime,
        started_counter: float,
        test_id: str,
        test_name: str,
        case_id: str,
        case_name: str,
    ) -> RequestResult:
        finished_at = datetime.now().astimezone()
        return RequestResult.cancelled_result(
            sequence=sequence,
            repetition=repetition,
            method=request.method,
            url=request.url,
            started_at=started_at,
            finished_at=finished_at,
            elapsed_ms=(perf_counter() - started_counter) * 1000,
            test_id=test_id,
            test_name=test_name,
            case_id=case_id,
            case_name=case_name,
        )
