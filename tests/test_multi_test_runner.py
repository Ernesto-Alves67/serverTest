import asyncio

from http_tester.models.request_config import HttpMethod, RequestConfig
from http_tester.models.request_case import RequestCase
from http_tester.models.test_config import TestConfig as ConcurrencyConfig
from http_tester.models.test_definition import TestDefinition as Definition
from http_tester.models.test_execution_result import TestExecutionState as ExecutionState
from http_tester.services.multi_test_runner import MultiTestRunner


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
