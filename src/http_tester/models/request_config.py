from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class HttpMethod(str, Enum):
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    PATCH = "PATCH"


@dataclass(frozen=True, slots=True)
class RequestConfig:
    name: str
    method: HttpMethod
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    authorization: str = ""
    content_type: str = ""
    body: str = ""
    timeout_seconds: float = 10.0

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Informe o nome do teste.")
        if not self.url.strip():
            raise ValueError("Informe a URL.")
        if not self.url.lower().startswith(("http://", "https://")):
            raise ValueError("A URL deve comecar com http:// ou https://.")
        if self.timeout_seconds <= 0:
            raise ValueError("O timeout deve ser maior que zero.")

    def effective_headers(self) -> dict[str, str]:
        headers = dict(self.headers)
        lower_names = {name.lower() for name in headers}
        if self.authorization.strip() and "authorization" not in lower_names:
            headers["Authorization"] = self.authorization.strip()
        if self.content_type.strip() and "content-type" not in lower_names:
            headers["Content-Type"] = self.content_type.strip()
        return headers

