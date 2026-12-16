import asyncio
from collections.abc import Awaitable, Callable

import pytest

from http_tester.models.request_case import RequestCase
from http_tester.models.request_config import HttpMethod, RequestConfig
from http_tester.models.request_result import RequestResult
from http_tester.models.test_config import TestConfig as ConcurrencyConfig
from http_tester.models.test_definition import TestDefinition as Definition
from http_tester.models.test_execution_result import TestExecutionState as ExecutionState
import http_tester.services.multi_test_runner as runner_module
from http_tester.services.multi_test_runner import MultiTestRunner


class StubRunner:
    def __init__(
        self, *, on_result: Callable[[RequestResult], None] | None = None
    ) -> None:
        self.is_cancel_requested = False
        self.cancel_calls = 0

    def request_cancel(self) -> None:
        self.is_cancel_requested = True
        self.cancel_calls += 1

    async def run(
        self,
        request: RequestConfig,
        _execution: ConcurrencyConfig,
        *,
        before_start: Callable[[], Awaitable[None]] | None = None,
        **_kwargs: object,
    ) -> list[RequestResult]:
        if before_start is not None:
            await before_start()
        if request.name == "Falha":
            raise RuntimeError("Falha de execução")
        return []


def make_definition(
    name: str,
    method: HttpMethod,
    url: str,
    cases: list[RequestCase],
) -> Definition:
    return Definition.create(
        RequestConfig(name=name, method=method, url=url),
        ConcurrencyConfig(
            total_requests=len(cases),
            max_concurrency=len(cases),
            simultaneous_start=True,
        ),
        cases,
    )


def test_two_routes_run_together_with_global_barrier() -> None:
    async def scenario() -> None:
        arrivals: list[tuple[str, bytes, float]] = []

        async def handle(
            reader: asyncio.StreamReader,
            writer: asyncio.StreamWriter,
        ) -> None:
            request_head = await reader.readuntil(b"\r\n\r\n")
            first_line = request_head.split(b"\r\n", 1)[0].decode()
            path = first_line.split()[1]
            content_length = 0
            for line in request_head.split(b"\r\n")[1:]:
                if line.lower().startswith(b"content-length:"):
                    content_length = int(line.split(b":", 1)[1].strip())
            request_body = (
                await reader.readexactly(content_length) if content_length else b""
            )
            arrivals.append((path, request_body, asyncio.get_running_loop().time()))
            await asyncio.sleep(0.02)
            body = b'{"ok":true}'
            writer.write(
                b"HTTP/1.1 200 OK\r\n"
                + f"Content-Length: {len(body)}\r\n".encode()
                + b"Content-Type: application/json\r\n"
                + b"Connection: close\r\n\r\n"
                + body
            )
            await writer.drain()
            writer.close()
            await writer.wait_closed()

        server = await asyncio.start_server(handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        write_cases = [
            RequestCase.create(
                name=f"arquivo-{index}",
                body=f'{{"arquivo":"arquivo-{index}.xml"}}',
            )
            for index in range(1, 6)
        ]
        read_cases = [
            RequestCase.create(
                name=f"arquivo-{index}",
                url=(
                    f"http://127.0.0.1:{port}/coletarArquivo"
                    f"?arquivo=arquivo-{index}.xml"
                ),
                body="",
            )
            for index in range(1, 6)
        ]
        definitions = [
            make_definition(
                "Gravar arquivo",
                HttpMethod.POST,
                f"http://127.0.0.1:{port}/gravarArquivo",
                write_cases,
            ),
            make_definition(
                "Recuperar arquivo",
                HttpMethod.GET,
                f"http://127.0.0.1:{port}/coletarArquivo",
                read_cases,
            ),
        ]
        results = []
        states: list[tuple[str, ExecutionState]] = []
        runner = MultiTestRunner(
            on_result=results.append,
            on_state=lambda test_id, state, _message: states.append((test_id, state)),
        )
        try:
            executions = await runner.run(definitions, synchronize_start=True)
        finally:
            server.close()
            await server.wait_closed()

        assert len(executions) == 2
        assert len(results) == 10
        assert {result.test_name for result in results} == {
            "Gravar arquivo",
            "Recuperar arquivo",
        }
        assert {result.case_name for result in results} == {
            f"arquivo-{index}" for index in range(1, 6)
        }
        assert sum(path == "/gravarArquivo" for path, _body, _time in arrivals) == 5
        assert sum(
            path.startswith("/coletarArquivo?arquivo=")
            for path, _body, _time in arrivals
        ) == 5
        write_bodies = {
            body.decode()
            for path, body, _time in arrivals
            if path == "/gravarArquivo"
        }
        assert write_bodies == {
            f'{{"arquivo":"arquivo-{index}.xml"}}' for index in range(1, 6)
        }
        first_by_path = {
            route: min(
                time
                for path, _body, time in arrivals
                if path.startswith(route)
            )
            for route in ("/gravarArquivo", "/coletarArquivo")
        }
        assert abs(
            first_by_path["/gravarArquivo"] - first_by_path["/coletarArquivo"]
        ) < 0.1
        for definition in definitions:
            definition_states = [
                state for test_id, state in states if test_id == definition.id
            ]
            assert definition_states == [
                ExecutionState.WAITING,
                ExecutionState.RUNNING,
                ExecutionState.COMPLETED,
            ]

    asyncio.run(scenario())


@pytest.mark.parametrize("synchronize_start", [False, True])
def test_failure_is_isolated_and_state_order_is_preserved(
    monkeypatch: pytest.MonkeyPatch,
    synchronize_start: bool,
) -> None:
    monkeypatch.setattr(runner_module, "ConcurrentTestRunner", StubRunner)

    async def scenario() -> None:
        definitions = [
            make_definition(
                name, HttpMethod.GET, "http://localhost/test",
                [RequestCase.create(name="Caso 1")],
            )
            for name in ("Falha", "Sucesso")
        ]
        states: list[tuple[str, ExecutionState, str]] = []

        def record_state(test_id: str, state: ExecutionState, message: str) -> None:
            states.append((test_id, state, message))

        runner = MultiTestRunner(on_state=record_state)

        executions = await runner.run(definitions, synchronize_start=synchronize_start)

        assert [execution.test_id for execution in executions] == [
            definition.id for definition in definitions
        ]
        assert executions[0].error_message == "RuntimeError: Falha de execução"
        assert executions[1].error_message == ""
        for definition, final_state in zip(
            definitions, (ExecutionState.ERROR, ExecutionState.COMPLETED)
        ):
            expected = [ExecutionState.RUNNING, final_state]
            if synchronize_start:
                expected.insert(0, ExecutionState.WAITING)
            definition_states = [
                state for test_id, state, _ in states if test_id == definition.id
            ]
            assert definition_states == expected
        assert (definitions[1].id, ExecutionState.COMPLETED, "") in states
        assert (
            definitions[0].id, ExecutionState.ERROR, executions[0].error_message,
        ) in states

    asyncio.run(scenario())


@pytest.mark.parametrize("target", [None, "first", "missing"])
def test_cancel_targets_only_the_requested_runners(target: str | None) -> None:
    runner = MultiTestRunner()
    first, second = StubRunner(), StubRunner()
    runner._runners = {"first": first, "second": second}

    runner.request_cancel(target)

    assert first.cancel_calls == (1 if target in (None, "first") else 0)
    assert second.cancel_calls == (1 if target is None else 0)
    assert runner.is_cancel_requested is (target is None)


def test_cancel_before_synchronized_run_reports_cancelled_states(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(runner_module, "ConcurrentTestRunner", StubRunner)

    async def scenario() -> None:
        definition = make_definition(
            "Cancelado",
            HttpMethod.GET,
            "http://localhost/test",
            [RequestCase.create(name="Caso 1")],
        )
        states: list[ExecutionState] = []
        runner = MultiTestRunner(
            on_state=lambda _id, state, _message: states.append(state)
        )
        runner.request_cancel()

        executions = await asyncio.wait_for(
            runner.run([definition], synchronize_start=True), timeout=2
        )

        assert states == [ExecutionState.WAITING, ExecutionState.CANCELLED]
        assert executions[0].cancelled is True
        assert executions[0].results == []
        assert executions[0].error_message == ""

    asyncio.run(scenario())
