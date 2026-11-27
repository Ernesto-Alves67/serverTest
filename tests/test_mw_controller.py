from datetime import datetime
from pathlib import Path

from http_tester.models.request_case import RequestCase
from http_tester.models.request_config import HttpMethod, RequestConfig
from http_tester.models.request_result import RequestResult
from http_tester.models.test_config import TestConfig as ConcurrencyConfig
from http_tester.repositories.test_repository import JsonTestRepository
from http_tester.ui.mw_controller import MainWindowController


def configuration(name: str) -> tuple[RequestConfig, ConcurrencyConfig, list[RequestCase]]:
    cases = [
        RequestCase.create(name="arquivo-1", body='{"arquivo":1}'),
        RequestCase.create(name="arquivo-2", body='{"arquivo":2}'),
    ]
    return (
        RequestConfig(
            name=name,
            method=HttpMethod.POST,
            url="http://localhost/gravar",
        ),
        ConcurrencyConfig(total_requests=2, max_concurrency=2),
        cases,
    )


def test_controller_owns_definition_crud(tmp_path: Path) -> None:
    controller = MainWindowController(JsonTestRepository(tmp_path / "tests.json"))
    request, execution, cases = configuration("Gravar")

    created = controller.save_definition(
        definition_id=None,
        request=request,
        execution=execution,
        cases=cases,
    )
    duplicate = controller.duplicate_definition(created.id)

    assert len(controller.definitions) == 2
    assert duplicate.id != created.id
    assert controller.definition_by_id(created.id) == created

    controller.delete_definition(created.id)
    reloaded = MainWindowController(JsonTestRepository(tmp_path / "tests.json"))
    reloaded.load_definitions()

    assert reloaded.definitions == [duplicate]


def test_controller_calculates_global_and_per_test_summary(tmp_path: Path) -> None:
    controller = MainWindowController(JsonTestRepository(tmp_path / "tests.json"))
    request, execution, cases = configuration("Gravar")
    definition = controller.save_definition(
        definition_id=None,
        request=request,
        execution=execution,
        cases=cases,
    )
    controller.begin_execution([definition])
    now = datetime.now().astimezone()
    result = RequestResult(
        sequence=1,
        repetition=1,
        started_at=now,
        finished_at=now,
        elapsed_ms=10,
        method=HttpMethod.POST,
        url=request.url,
        test_id=definition.id,
        test_name=definition.name,
        status_code=200,
        success=True,
    )

    global_summary = controller.calculate_summary([result])
    test_summary = controller.calculate_summary([result], test_id=definition.id)

    assert global_summary.planned == test_summary.planned == 2
    assert global_summary.completed == test_summary.completed == 1


def test_continuous_execution_has_no_fixed_planned_summary(tmp_path: Path) -> None:
    controller = MainWindowController(JsonTestRepository(tmp_path / "tests.json"))
    request, execution, cases = configuration("Monitorar")
    continuous = ConcurrencyConfig(
        total_requests=execution.total_requests,
        max_concurrency=execution.max_concurrency,
        repeat_until_stopped=True,
        repetition_interval_ms=2_000,
    )
    definition = controller.save_definition(
        definition_id=None,
        request=request,
        execution=continuous,
        cases=cases,
    )

    controller.begin_execution([definition])

    assert controller.calculate_summary([]).planned is None
    assert controller.calculate_summary([], test_id=definition.id).planned is None
