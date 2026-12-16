from dataclasses import replace
from datetime import datetime
from pathlib import Path
import json

import pytest

from http_tester.models.request_case import RequestCase
from http_tester.models.request_config import HttpMethod, RequestConfig
from http_tester.models.request_result import RequestResult
from http_tester.models.test_config import TestConfig as ConcurrencyConfig
from http_tester.repositories.test_repository import (
    JsonTestRepository,
    TestRepositoryError as RepositoryError,
)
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


@pytest.mark.parametrize("continuous", [False, True])
def test_summary_filters_results_and_keeps_each_tests_planned_total(
    tmp_path: Path,
    continuous: bool,
) -> None:
    controller = MainWindowController(JsonTestRepository(tmp_path / "tests.json"))
    request, execution, cases = configuration("Primeiro")
    first = controller.save_definition(
        definition_id=None,
        request=request,
        execution=execution,
        cases=cases,
    )
    second = controller.save_definition(
        definition_id=None,
        request=replace(request, name="Segundo"),
        execution=replace(
            execution,
            repetitions=3,
            repeat_until_stopped=continuous,
            repetition_interval_ms=100,
        ),
        cases=cases,
    )
    now = datetime.now().astimezone()
    results = [
        RequestResult(
            sequence=1,
            repetition=1,
            started_at=now,
            finished_at=now,
            elapsed_ms=10,
            method=request.method,
            url=request.url,
            test_id=definition.id,
            status_code=200,
            success=True,
        )
        for definition in (first, second)
    ]
    controller.begin_execution([first, second])

    global_summary = controller.calculate_summary(results)
    first_summary = controller.calculate_summary(results, test_id=first.id)
    second_summary = controller.calculate_summary(results, test_id=second.id)
    missing_summary = controller.calculate_summary(results, test_id="missing")

    assert global_summary.planned == (None if continuous else 8)
    assert global_summary.completed == 2
    assert first_summary.planned == 2
    assert first_summary.completed == 1
    assert second_summary.planned == (None if continuous else 6)
    assert missing_summary.planned == 0
    assert missing_summary.completed == 0

    controller.clear_execution()

    summary = controller.calculate_summary([])
    assert summary.planned == 0
    assert summary.requests_per_second == 0.0


def test_import_export_adds_tests_without_overwriting_existing_ids(tmp_path: Path) -> None:
    repository = JsonTestRepository(tmp_path / "data" / "tests.json")
    controller = MainWindowController(repository)
    request, execution, cases = configuration("Gravar")
    request = replace(
        request, headers={"X-Base": "base"}, authorization="Bearer example",
        content_type="application/json", body='{"default":true}',
        timeout_seconds=3.5,
    )
    cases[0] = replace(cases[0], headers={"X-Case": "first"}, body=None)
    cases[1] = replace(cases[1], url="http://localhost/other", body="")
    original = controller.save_definition(
        definition_id=None, request=request, execution=execution, cases=cases,
    )
    export_path = tmp_path / "export.json"
    controller.export_test_file(export_path, synchronize_start=True)
    exported_bytes = export_path.read_bytes()

    imported = controller.import_test_file(export_path)

    assert len(controller.definitions) == 2
    assert controller.definitions[0] == original
    assert imported.synchronize_start is True
    assert imported.definitions[0].id != original.id
    assert replace(imported.definitions[0], id=original.id) == original
    assert repository.list_all() == controller.definitions
    assert export_path.read_bytes() == exported_bytes

    other = MainWindowController(JsonTestRepository(tmp_path / "other" / "tests.json"))
    assert other.import_test_file(export_path).definitions == [original]


def test_invalid_import_does_not_change_saved_or_loaded_tests(tmp_path: Path) -> None:
    repository = JsonTestRepository(tmp_path / "tests.json")
    controller = MainWindowController(repository)
    request, execution, cases = configuration("Existente")
    original = controller.save_definition(
        definition_id=None, request=request, execution=execution, cases=cases,
    )
    saved_bytes = repository.path.read_bytes()
    invalid_path = tmp_path / "invalid.json"
    invalid_path.write_text(
        json.dumps({"tests": [original.to_dict(), {"name": "Inválido"}]}),
        encoding="utf-8",
    )

    with pytest.raises(RepositoryError):
        controller.import_test_file(invalid_path)

    assert controller.definitions == [original]
    assert repository.path.read_bytes() == saved_bytes


def test_import_save_failure_keeps_loaded_tests_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = JsonTestRepository(tmp_path / "tests.json")
    controller = MainWindowController(repository)
    request, execution, cases = configuration("Existente")
    original = controller.save_definition(
        definition_id=None, request=request, execution=execution, cases=cases,
    )
    export_path = tmp_path / "export.json"
    controller.export_test_file(export_path, synchronize_start=False)

    def fail_save(_definitions: object) -> None:
        raise RepositoryError("Sem permissão para salvar")

    monkeypatch.setattr(repository, "save_all", fail_save)
    with pytest.raises(RepositoryError, match="Sem permissão"):
        controller.import_test_file(export_path)
    assert controller.definitions == [original]


def test_export_requires_at_least_one_saved_test(tmp_path: Path) -> None:
    controller = MainWindowController(JsonTestRepository(tmp_path / "tests.json"))
    path = tmp_path / "export.json"
    with pytest.raises(ValueError, match="pelo menos um teste"):
        controller.export_test_file(path, synchronize_start=False)
    assert not path.exists()
