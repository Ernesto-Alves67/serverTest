from __future__ import annotations

import asyncio
from datetime import datetime
from time import perf_counter

import httpx

from http_tester.models.request_config import RequestConfig
from http_tester.models.request_result import RequestResult


class HttpExecutor:
    """Executa uma unica requisicao sem conhecer interface ou concorrencia."""

    def __init__(self, response_preview_limit: int = 64 * 1024) -> None:
        if response_preview_limit <= 0:
            raise ValueError("O limite de previa deve ser maior que zero.")
        self._response_preview_limit = response_preview_limit

    async def execute(
        self,
        client: httpx.AsyncClient,
        request: RequestConfig,
        *,
        sequence: int,
        repetition: int,
        test_id: str = "",
        test_name: str = "",
        case_id: str = "",
        case_name: str = "",
    ) -> RequestResult:
        started_at = datetime.now().astimezone()
        started_counter = perf_counter()
        status_code: int | None = None
        response_size = 0
        response_preview = bytearray()
        response_headers: dict[str, str] = {}
        response_encoding = "utf-8"

        try:
            body = request.body.encode("utf-8") if request.body else None
            timeout = httpx.Timeout(request.timeout_seconds)
            async with asyncio.timeout(request.timeout_seconds):
                async with client.stream(
                    request.method.value,
                    request.url,
                    headers=request.effective_headers(),
                    content=body,
                    timeout=timeout,
                ) as response:
                    status_code = response.status_code
                    response_headers = dict(response.headers)
                    response_encoding = response.encoding or "utf-8"
                    async for chunk in response.aiter_bytes():
                        response_size += len(chunk)
                        remaining = self._response_preview_limit - len(response_preview)
                        if remaining > 0:
                            response_preview.extend(chunk[:remaining])

            return self._build_result(
                request=request,
                sequence=sequence,
                repetition=repetition,
                started_at=started_at,
                started_counter=started_counter,
                status_code=status_code,
                response_size=response_size,
                response_preview=response_preview,
                response_encoding=response_encoding,
                response_headers=response_headers,
                test_id=test_id,
                test_name=test_name,
                case_id=case_id,
                case_name=case_name,
            )
        except asyncio.CancelledError:
            raise
        except (TimeoutError, httpx.TimeoutException) as exc:
            return self._build_result(
                request=request,
                sequence=sequence,
                repetition=repetition,
                started_at=started_at,
                started_counter=started_counter,
                status_code=status_code,
                response_size=response_size,
                response_preview=response_preview,
                response_encoding=response_encoding,
                response_headers=response_headers,
                exception_type=type(exc).__name__,
                exception_message=f"Timeout de {request.timeout_seconds:g} s excedido.",
                test_id=test_id,
                test_name=test_name,
                case_id=case_id,
                case_name=case_name,
            )
        except Exception as exc:  # noqa: BLE001 - a falha precisa virar resultado
            return self._build_result(
                request=request,
                sequence=sequence,
                repetition=repetition,
                started_at=started_at,
                started_counter=started_counter,
                status_code=status_code,
                response_size=response_size,
                response_preview=response_preview,
                response_encoding=response_encoding,
                response_headers=response_headers,
                exception_type=type(exc).__name__,
                exception_message=str(exc),
                test_id=test_id,
                test_name=test_name,
                case_id=case_id,
                case_name=case_name,
            )

    def _build_result(
        self,
        *,
        request: RequestConfig,
        sequence: int,
        repetition: int,
        started_at: datetime,
        started_counter: float,
        status_code: int | None,
        response_size: int,
        response_preview: bytearray,
        response_encoding: str,
        response_headers: dict[str, str],
        exception_type: str = "",
        exception_message: str = "",
        test_id: str = "",
        test_name: str = "",
        case_id: str = "",
        case_name: str = "",
    ) -> RequestResult:
        finished_at = datetime.now().astimezone()
        elapsed_ms = (perf_counter() - started_counter) * 1000
        try:
            response_body = bytes(response_preview).decode(
                response_encoding, errors="replace"
            )
        except LookupError:
            response_body = bytes(response_preview).decode("utf-8", errors="replace")

        return RequestResult(
            sequence=sequence,
            repetition=repetition,
            started_at=started_at,
            finished_at=finished_at,
            elapsed_ms=elapsed_ms,
            method=request.method,
            url=request.url,
            test_id=test_id,
            test_name=test_name or request.name,
            case_id=case_id,
            case_name=case_name,
            status_code=status_code,
            response_size_bytes=response_size,
            response_body=response_body,
            response_body_truncated=response_size > len(response_preview),
            response_headers=response_headers,
            exception_type=exception_type,
            exception_message=exception_message,
            success=(
                not exception_type
                and status_code is not None
                and 200 <= status_code < 300
            ),
        )
