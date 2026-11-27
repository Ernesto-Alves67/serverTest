from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5

from http_tester.models.request_case import RequestCase
from http_tester.models.request_config import HttpMethod, RequestConfig
from http_tester.models.test_config import TestConfig


@dataclass(frozen=True, slots=True)
class TestDefinition:
    id: str
    request: RequestConfig
    execution: TestConfig
    cases: tuple[RequestCase, ...]

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("O teste deve possuir um identificador.")
        if not self.cases:
            raise ValueError("O teste deve possuir pelo menos um caso.")
        if self.execution.total_requests != len(self.cases):
            raise ValueError("O total de requisições deve ser igual ao número de casos.")

    @property
    def name(self) -> str:
        return self.request.name

    @classmethod
    def create(
        cls,
        request: RequestConfig,
        execution: TestConfig,
        cases: list[RequestCase] | tuple[RequestCase, ...] | None = None,
    ) -> "TestDefinition":
        if cases is None:
            case_items = tuple(
                RequestCase.create(name=f"Caso {index}", body=request.body)
                for index in range(1, execution.total_requests + 1)
            )
        else:
            case_items = tuple(cases)
        if not case_items:
            raise ValueError("O teste deve possuir pelo menos um caso.")
        aligned_execution = replace(execution, total_requests=len(case_items))
        return cls(
            id=str(uuid4()),
            request=request,
            execution=aligned_execution,
            cases=case_items,
        )

    def duplicate(self) -> "TestDefinition":
        copied_request = RequestConfig(
            name=f"{self.name} (cópia)",
            method=self.request.method,
            url=self.request.url,
            headers=dict(self.request.headers),
            authorization=self.request.authorization,
            content_type=self.request.content_type,
            body=self.request.body,
            timeout_seconds=self.request.timeout_seconds,
        )
        return TestDefinition.create(
            copied_request,
            self.execution,
            [case.duplicate() for case in self.cases],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.request.name,
            "method": self.request.method.value,
            "url": self.request.url,
            "headers": dict(self.request.headers),
            "authorization": self.request.authorization,
            "content_type": self.request.content_type,
            "body": self.request.body,
            "timeout": self.request.timeout_seconds,
            "total_requests": self.execution.total_requests,
            "concurrency": self.execution.max_concurrency,
            "repetitions": self.execution.repetitions,
            "interval_ms": self.execution.interval_ms,
            "simultaneous_start": self.execution.simultaneous_start,
            "repeat_until_stopped": self.execution.repeat_until_stopped,
            "repetition_interval_ms": self.execution.repetition_interval_ms,
            "cases": [case.to_dict() for case in self.cases],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TestDefinition":
        raw_headers = data.get("headers", {})
        if not isinstance(raw_headers, dict):
            raise ValueError("O campo headers deve ser um objeto JSON.")
        headers = {str(name): str(value) for name, value in raw_headers.items()}
        request = RequestConfig(
            name=str(data["name"]),
            method=HttpMethod(str(data["method"])),
            url=str(data["url"]),
            headers=headers,
            authorization=str(data.get("authorization", "")),
            content_type=str(data.get("content_type", "")),
            body=str(data.get("body", "")),
            timeout_seconds=float(data.get("timeout", 10.0)),
        )
        test_id = str(data["id"])
        raw_cases = data.get("cases")
        if raw_cases is None:
            legacy_total = int(data.get("total_requests", 1))
            cases = tuple(
                RequestCase(
                    id=str(uuid5(NAMESPACE_URL, f"{test_id}/case/{index}")),
                    name=f"Caso {index}",
                    body=request.body,
                )
                for index in range(1, legacy_total + 1)
            )
        else:
            if not isinstance(raw_cases, list):
                raise ValueError("O campo cases deve ser uma lista.")
            cases = tuple(RequestCase.from_dict(item) for item in raw_cases)

        execution = TestConfig(
            total_requests=len(cases),
            max_concurrency=int(data.get("concurrency", 1)),
            repetitions=int(data.get("repetitions", 1)),
            interval_ms=int(data.get("interval_ms", 0)),
            simultaneous_start=bool(data.get("simultaneous_start", False)),
            repeat_until_stopped=bool(data.get("repeat_until_stopped", False)),
            repetition_interval_ms=int(data.get("repetition_interval_ms", 0)),
        )
        return cls(id=test_id, request=request, execution=execution, cases=cases)
