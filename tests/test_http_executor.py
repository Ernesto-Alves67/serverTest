import asyncio

import httpx

from http_tester.models.request_config import HttpMethod, RequestConfig
from http_tester.services.http_executor import HttpExecutor


def test_executor_records_status_size_and_preview() -> None:
    async def scenario() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            assert request.headers["x-test"] == "value"
            return httpx.Response(
                200,
                headers={"Content-Type": "text/plain; charset=utf-8"},
                content="abcdefghij".encode(),
            )

        request = RequestConfig(
            name="Mock",
            method=HttpMethod.GET,
            url="https://example.test/resource",
            headers={"X-Test": "value"},
        )
        executor = HttpExecutor(response_preview_limit=5)
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            result = await executor.execute(
                client, request, sequence=1, repetition=1
            )

        assert result.success is True
        assert result.status_code == 200
        assert result.response_size_bytes == 10
        assert result.response_body == "abcde"
        assert result.response_body_truncated is True

    asyncio.run(scenario())


def test_executor_turns_connection_error_into_result() -> None:
    async def scenario() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("offline", request=request)

        request = RequestConfig(
            name="Mock",
            method=HttpMethod.GET,
            url="https://example.test/resource",
        )
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            result = await HttpExecutor().execute(
                client, request, sequence=1, repetition=1
            )

        assert result.success is False
        assert result.exception_type == "ConnectError"
        assert "offline" in result.exception_message

    asyncio.run(scenario())


def test_executor_preserves_409_status_and_plain_text_body() -> None:
    async def scenario() -> None:
        message = (
            "Tempo limite aguardando liberacao do arquivo: "
            "NF-e NR_3020 ID_1778623.xml"
        )

        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                409,
                headers={"Content-Type": "text/plain;charset=UTF-8"},
                content=message.encode("utf-8"),
            )

        request = RequestConfig(
            name="Conflito",
            method=HttpMethod.GET,
            url="https://example.test/arquivo",
        )
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            result = await HttpExecutor().execute(
                client, request, sequence=1, repetition=1
            )

        assert result.status_code == 409
        assert result.status_label == "409"
        assert result.success is False
        assert result.response_body == message
        assert result.response_size_bytes == len(message.encode("utf-8"))
        assert result.exception_type == ""

    asyncio.run(scenario())


def test_timeout_has_explicit_table_labels() -> None:
    async def scenario() -> None:
        async def handler(_request: httpx.Request) -> httpx.Response:
            await asyncio.sleep(0.05)
            return httpx.Response(200)

        request = RequestConfig(
            name="Timeout",
            method=HttpMethod.GET,
            url="https://example.test/arquivo",
            timeout_seconds=0.01,
        )
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            result = await HttpExecutor().execute(
                client, request, sequence=1, repetition=1
            )

        assert result.status_code is None
        assert result.status_label == "Timeout"
        assert result.state_label == "Timeout"

    asyncio.run(scenario())
