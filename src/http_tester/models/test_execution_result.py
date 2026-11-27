from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from http_tester.models.request_result import RequestResult


class TestExecutionState(str, Enum):
    STOPPED = "Parado"
    WAITING = "Aguardando"
    RUNNING = "Executando"
    COMPLETED = "Concluído"
    CANCELLED = "Cancelado"
    ERROR = "Erro"


@dataclass(frozen=True, slots=True)
class TestExecutionResult:
    test_id: str
    test_name: str
    results: list[RequestResult] = field(default_factory=list)
    cancelled: bool = False
    error_message: str = ""

