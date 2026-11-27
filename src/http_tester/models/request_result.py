from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from http_tester.models.request_config import HttpMethod


@dataclass(frozen=True, slots=True)
class RequestResult:
    sequence: int
    repetition: int
    started_at: datetime
    finished_at: datetime
    elapsed_ms: float
    method: HttpMethod
    url: str
    test_id: str = ""
    test_name: str = ""
    case_id: str = ""
    case_name: str = ""
    status_code: int | None = None
    response_size_bytes: int = 0
    response_body: str = ""
    response_body_truncated: bool = False
    response_headers: dict[str, str] = field(default_factory=dict)
    exception_type: str = ""
    exception_message: str = ""
    success: bool = False
    cancelled: bool = False

    @classmethod
    def cancelled_result(
        cls,
        *,
        sequence: int,
        repetition: int,
        method: HttpMethod,
        url: str,
        started_at: datetime,
        finished_at: datetime,
        elapsed_ms: float,
        test_id: str = "",
        test_name: str = "",
        case_id: str = "",
        case_name: str = "",
    ) -> "RequestResult":
        return cls(
            sequence=sequence,
            repetition=repetition,
            started_at=started_at,
            finished_at=finished_at,
            elapsed_ms=elapsed_ms,
            method=method,
            url=url,
            test_id=test_id,
            test_name=test_name,
            case_id=case_id,
            case_name=case_name,
            exception_type="CancelledError",
            exception_message="Requisicao cancelada pelo usuario.",
            cancelled=True,
        )

    @property
    def state_label(self) -> str:
        if self.cancelled:
            return "Cancelada"
        if self.success:
            return "Sucesso"
        if "timeout" in self.exception_type.lower():
            return "Timeout"
        return "Falha"

    @property
    def status_label(self) -> str:
        if self.status_code is not None:
            return str(self.status_code)
        if self.cancelled:
            return "Cancelado"
        if "timeout" in self.exception_type.lower():
            return "Timeout"
        if self.exception_type:
            return "Erro"
        return "-"
