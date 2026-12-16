from __future__ import annotations

import asyncio
import threading
from collections.abc import Awaitable, Callable

from http_tester.models.request_result import RequestResult
from http_tester.models.test_definition import TestDefinition
from http_tester.models.test_execution_result import (
    TestExecutionResult,
    TestExecutionState,
)
from http_tester.services.concurrent_test_runner import ConcurrentTestRunner

ResultCallback = Callable[[RequestResult], None]
StateCallback = Callable[[str, TestExecutionState, str], None]


class MultiTestRunner:
    """Coordena varios runners independentes no mesmo event loop."""

    def __init__(
        self,
        *,
        on_result: ResultCallback | None = None,
        on_state: StateCallback | None = None,
    ) -> None:
        self._on_result = on_result
        self._on_state = on_state
        self._cancel_requested = threading.Event()
        self._runners: dict[str, ConcurrentTestRunner] = {}
        self._runners_lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._global_gate: asyncio.Event | None = None

    @property
    def is_cancel_requested(self) -> bool:
        return self._cancel_requested.is_set()

    def request_cancel(self, test_id: str | None = None) -> None:
        """Cancela todos os testes ou um teste especifico."""
        if test_id is None:
            self._cancel_requested.set()
        with self._runners_lock:
            if test_id is None:
                runners = list(self._runners.values())
            elif test_id in self._runners:
                runners = [self._runners[test_id]]
            else:
                runners = []
        for runner in runners:
            runner.request_cancel()
        loop = self._loop
        if loop is not None and loop.is_running():
            loop.call_soon_threadsafe(self._release_global_gate)

    async def run(
        self,
        definitions: list[TestDefinition],
        *,
        synchronize_start: bool = False,
    ) -> list[TestExecutionResult]:
        if not definitions:
            raise ValueError("Selecione pelo menos um teste.")
        test_ids = [definition.id for definition in definitions]
        if len(test_ids) != len(set(test_ids)):
            raise ValueError("Os testes selecionados devem possuir IDs únicos.")

        self._loop = asyncio.get_running_loop()
        self._global_gate = asyncio.Event() if synchronize_start else None
        ready_count = 0
        ready_lock = asyncio.Lock()

        with self._runners_lock:
            self._runners = {
                definition.id: ConcurrentTestRunner(on_result=self._publish_result)
                for definition in definitions
            }
            runners = list(self._runners.values())
        if self.is_cancel_requested:
            for runner in runners:
                runner.request_cancel()

        async def wait_for_global_start(definition: TestDefinition) -> None:
            nonlocal ready_count
            gate = self._global_gate
            if gate is None:
                return
            self._publish_state(definition.id, TestExecutionState.WAITING)
            async with ready_lock:
                ready_count += 1
                if ready_count == len(definitions) or self.is_cancel_requested:
                    gate.set()
            await gate.wait()
            if self.is_cancel_requested:
                raise asyncio.CancelledError

        try:
            tasks = [
                asyncio.create_task(
                    self._run_definition(
                        definition,
                        synchronize_start=synchronize_start,
                        wait_for_global_start=wait_for_global_start,
                    )
                )
                for definition in definitions
            ]
            return await asyncio.gather(*tasks)
        finally:
            with self._runners_lock:
                self._runners.clear()
            self._global_gate = None
            self._loop = None

    async def _run_definition(
        self,
        definition: TestDefinition,
        *,
        synchronize_start: bool,
        wait_for_global_start: Callable[[TestDefinition], Awaitable[None]],
    ) -> TestExecutionResult:
        runner = self._runners[definition.id]
        try:
            if not synchronize_start:
                self._publish_state(definition.id, TestExecutionState.RUNNING)

            async def before_start() -> None:
                await wait_for_global_start(definition)
                self._publish_state(definition.id, TestExecutionState.RUNNING)

            results = await runner.run(
                definition.request,
                definition.execution,
                test_id=definition.id,
                test_name=definition.name,
                before_start=before_start if synchronize_start else None,
                request_cases=definition.cases,
            )
            cancelled = runner.is_cancel_requested or self.is_cancel_requested
            state = (
                TestExecutionState.CANCELLED
                if cancelled
                else TestExecutionState.COMPLETED
            )
            self._publish_state(definition.id, state)
            return TestExecutionResult(
                test_id=definition.id,
                test_name=definition.name,
                results=results,
                cancelled=cancelled,
            )
        except asyncio.CancelledError:
            self._publish_state(definition.id, TestExecutionState.CANCELLED)
            return TestExecutionResult(
                test_id=definition.id,
                test_name=definition.name,
                cancelled=True,
            )
        except Exception as exc:  # noqa: BLE001 - erro isolado por teste
            message = f"{type(exc).__name__}: {exc}"
            self._publish_state(definition.id, TestExecutionState.ERROR, message)
            return TestExecutionResult(
                test_id=definition.id,
                test_name=definition.name,
                error_message=message,
            )

    def _release_global_gate(self) -> None:
        if self._global_gate is not None:
            self._global_gate.set()

    def _publish_result(self, result: RequestResult) -> None:
        if self._on_result is not None:
            self._on_result(result)

    def _publish_state(
        self,
        test_id: str,
        state: TestExecutionState,
        message: str = "",
    ) -> None:
        if self._on_state is not None:
            self._on_state(test_id, state, message)
