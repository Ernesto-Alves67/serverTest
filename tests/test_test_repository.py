import json
from pathlib import Path

import pytest

from http_tester.models.request_config import HttpMethod, RequestConfig
from http_tester.models.test_config import TestConfig as ConcurrencyConfig
from http_tester.models.test_definition import TestDefinition as Definition
from http_tester.repositories.test_repository import (
    JsonTestRepository,
    TestFileContext as FileContext,
    TestRepositoryError as RepositoryError,
)


def definition(name: str = "Gravar arquivo") -> Definition:
    return Definition.create(
        RequestConfig(
            name=name,
            method=HttpMethod.POST,
            url="http://localhost:5978/gravarArquivo",
            headers={"X-Test": "persistencia"},
            authorization="Bearer token",
            content_type="application/json",
            body='{"arquivo":"X"}',
            timeout_seconds=12.5,
        ),
        ConcurrencyConfig(
            total_requests=20,
            max_concurrency=5,
            repetitions=2,
            interval_ms=10,
            simultaneous_start=True,
            repeat_until_stopped=True,
            repetition_interval_ms=2_000,
        ),
    )


def test_repository_round_trip(tmp_path: Path) -> None:
    repository = JsonTestRepository(tmp_path / "data" / "tests.json")
    original = definition()

    repository.save_all([original])
    loaded = repository.list_all()

    assert loaded == [original]
    assert len(loaded[0].cases) == loaded[0].execution.total_requests == 20
    assert repository.path.exists()


def test_duplicate_gets_new_identity_and_name() -> None:
    original = definition()

    duplicate = original.duplicate()

    assert duplicate.id != original.id
    assert duplicate.name == "Gravar arquivo (cópia)"
    assert duplicate.execution == original.execution


def test_legacy_definition_is_migrated_to_one_case_per_request(
    tmp_path: Path,
) -> None:
    path = tmp_path / "tests.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "tests": [
                    {
                        "id": "legacy-id",
                        "name": "Legado",
                        "method": "POST",
                        "url": "http://localhost/gravar",
                        "body": '{"valor":1}',
                        "total_requests": 3,
                        "concurrency": 2,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    first_load = JsonTestRepository(path).list_all()[0]
    second_load = JsonTestRepository(path).list_all()[0]

    assert len(first_load.cases) == first_load.execution.total_requests == 3
    assert [case.id for case in first_load.cases] == [
        case.id for case in second_load.cases
    ]
    assert JsonTestRepository(path).load_test_file().definitions == [first_load]


def test_portable_file_preserves_full_request_and_execution_context(tmp_path: Path) -> None:
    original = definition()
    repository = JsonTestRepository(tmp_path / "requests.json")

    repository.save_test_file(FileContext([original], synchronize_start=True))
    restored = repository.load_test_file()

    assert restored.definitions == [original]
    assert restored.synchronize_start is True
    payload = json.loads(repository.path.read_text(encoding="utf-8"))
    assert set(payload) == {"format", "version", "context", "tests"}
    assert payload["format"] == "http-tester-tests"
    assert payload["version"] == 1
    assert payload["context"] == {"synchronize_start": True}
    assert payload["tests"] == [original.to_dict()]


def test_import_accepts_existing_local_catalog_and_utf8_bom(tmp_path: Path) -> None:
    repository = JsonTestRepository(tmp_path / "tests.json")
    original = definition()
    repository.save_all([original])
    repository.path.write_text(
        repository.path.read_text(encoding="utf-8"), encoding="utf-8-sig"
    )

    context = repository.load_test_file()

    assert context.definitions == [original]
    assert context.synchronize_start is False


@pytest.mark.parametrize("payload", [
    [],
    {"appearance": {"theme": "grafite_dark"}},
    {"tests": []},
    {"tests": "invalid"},
    {"tests": [None]},
    {"tests": [{"cases": [None]}]},
    {"format": "other", "tests": [{}]},
    {"format": "http-tester-tests", "version": 2, "tests": [{}]},
    {"version": True, "tests": [{}]},
    {"context": [], "tests": [{}]},
    {"context": {"synchronize_start": "false"}, "tests": [{}]},
])
def test_import_rejects_invalid_structure(tmp_path: Path, payload: object) -> None:
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(RepositoryError, match="Não foi possível importar"):
        JsonTestRepository(path).load_test_file()


@pytest.mark.parametrize("duplicate_cases", [False, True])
def test_import_rejects_ambiguous_identifiers(
    tmp_path: Path, duplicate_cases: bool,
) -> None:
    original = definition().to_dict()
    if duplicate_cases:
        original["cases"][1]["id"] = original["cases"][0]["id"]
        tests = [original]
    else:
        tests = [original, original]
    path = tmp_path / "ambiguous.json"
    path.write_text(json.dumps({"tests": tests}), encoding="utf-8")

    with pytest.raises(RepositoryError, match="repetidos"):
        JsonTestRepository(path).load_test_file()


def test_import_reports_missing_and_malformed_files(tmp_path: Path) -> None:
    path = tmp_path / "missing.json"
    with pytest.raises(RepositoryError):
        JsonTestRepository(path).load_test_file()
    path.write_text("{invalid json", encoding="utf-8")
    with pytest.raises(RepositoryError):
        JsonTestRepository(path).load_test_file()
