import pytest

from http_tester.models.request_config import HttpMethod, RequestConfig
from http_tester.models.request_case import RequestCase
from http_tester.models.test_config import TestConfig as ConcurrencyConfig
from http_tester.models.test_definition import TestDefinition as Definition


def test_effective_headers_preserve_explicit_values() -> None:
    config = RequestConfig(
        name="Teste",
        method=HttpMethod.POST,
        url="http://localhost/api",
        headers={"authorization": "Explicit", "Content-Type": "text/plain"},
        authorization="Bearer ignored",
        content_type="application/json",
    )

    assert config.effective_headers() == {
        "authorization": "Explicit",
        "Content-Type": "text/plain",
    }


def test_total_planned_uses_repetitions() -> None:
    config = ConcurrencyConfig(total_requests=20, max_concurrency=5, repetitions=3)

    assert config.total_planned == 60


def test_continuous_execution_has_no_fixed_planned_total() -> None:
    config = ConcurrencyConfig(
        total_requests=5,
        max_concurrency=5,
        repeat_until_stopped=True,
        repetition_interval_ms=2_000,
    )

    assert config.total_planned is None


def test_continuous_execution_requires_a_positive_interval() -> None:
    with pytest.raises(ValueError, match="intervalo maior que zero"):
        ConcurrencyConfig(
            total_requests=1,
            max_concurrency=1,
            repeat_until_stopped=True,
        )


def test_concurrency_cannot_exceed_total() -> None:
    with pytest.raises(ValueError, match="concorrencia"):
        ConcurrencyConfig(total_requests=2, max_concurrency=3)


def test_case_materializes_distinct_body_url_and_headers() -> None:
    base = RequestConfig(
        name="Gravar",
        method=HttpMethod.POST,
        url="http://localhost/gravar",
        headers={"X-Base": "sim", "X-Value": "base"},
        body='{"arquivo":"padrao"}',
    )
    request_case = RequestCase.create(
        name="arquivo-B",
        url="http://localhost/gravar?arquivo=B",
        headers={"X-Value": "caso"},
        body='{"arquivo":"B"}',
    )

    materialized = request_case.materialize(base)

    assert materialized.url.endswith("arquivo=B")
    assert materialized.body == '{"arquivo":"B"}'
    assert materialized.headers == {"X-Base": "sim", "X-Value": "caso"}


def test_definition_aligns_request_total_with_cases() -> None:
    request = RequestConfig(
        name="Coletar",
        method=HttpMethod.GET,
        url="http://localhost/coletar",
    )
    cases = [RequestCase.create(name=f"arquivo-{index}") for index in range(5)]

    definition = Definition.create(
        request,
        ConcurrencyConfig(total_requests=99, max_concurrency=5),
        cases,
    )

    assert definition.execution.total_requests == len(definition.cases) == 5
