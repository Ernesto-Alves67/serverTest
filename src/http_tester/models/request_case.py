from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from http_tester.models.request_config import RequestConfig


@dataclass(frozen=True, slots=True)
class RequestCase:
    id: str
    name: str
    body: str | None = None
    url: str | None = None
    headers: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("O caso deve possuir um identificador.")
        if not self.name.strip():
            raise ValueError("Informe o nome do caso.")
        if self.url and not self.url.lower().startswith(("http://", "https://")):
            raise ValueError("A URL do caso deve começar com http:// ou https://.")

    @classmethod
    def create(
        cls,
        *,
        name: str,
        body: str | None = None,
        url: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> "RequestCase":
        return cls(
            id=str(uuid4()),
            name=name,
            body=body,
            url=url or None,
            headers=dict(headers or {}),
        )

    def duplicate(self) -> "RequestCase":
        return RequestCase.create(
            name=f"{self.name} (cópia)",
            body=self.body,
            url=self.url,
            headers=self.headers,
        )

    def materialize(self, base: RequestConfig) -> RequestConfig:
        headers = dict(base.headers)
        headers.update(self.headers)
        return RequestConfig(
            name=base.name,
            method=base.method,
            url=self.url or base.url,
            headers=headers,
            authorization=base.authorization,
            content_type=base.content_type,
            body=base.body if self.body is None else self.body,
            timeout_seconds=base.timeout_seconds,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "url": self.url,
            "headers": dict(self.headers),
            "body": self.body,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RequestCase":
        raw_headers = data.get("headers", {})
        if not isinstance(raw_headers, dict):
            raise ValueError("Os headers do caso devem ser um objeto JSON.")
        raw_body = data.get("body")
        raw_url = data.get("url")
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            body=None if raw_body is None else str(raw_body),
            url=None if not raw_url else str(raw_url),
            headers={str(name): str(value) for name, value in raw_headers.items()},
        )

