from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from http_tester.models.test_definition import TestDefinition


class TestRepositoryError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class TestFileContext:
    """Testes de requisições e opções compartilhadas da execução exportada."""

    definitions: list[TestDefinition]
    synchronize_start: bool = False


class JsonTestRepository:
    def __init__(self, path: Path | str = Path("data/tests.json")) -> None:
        self.path = Path(path)

    def list_all(self) -> list[TestDefinition]:
        if not self.path.exists():
            return []
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            raw_tests = payload.get("tests", [])
            if not isinstance(raw_tests, list):
                raise ValueError("A propriedade tests deve ser uma lista.")
            return [TestDefinition.from_dict(item) for item in raw_tests]
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise TestRepositoryError(
                f"Não foi possível carregar {self.path}: {exc}"
            ) from exc

    def save_all(self, definitions: list[TestDefinition]) -> None:
        payload = {
            "version": 3,
            "tests": [definition.to_dict() for definition in definitions],
        }
        self._save_payload(payload)

    def load_test_file(self) -> TestFileContext:
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8-sig"))
            if not isinstance(payload, dict):
                raise ValueError("O arquivo deve conter um objeto JSON de testes.")
            file_format = payload.get("format")
            version = payload.get("version", 1)
            if file_format is not None:
                if (
                    file_format != "http-tester-tests"
                    or type(version) is not int
                    or version != 1
                ):
                    raise ValueError(
                        "Formato ou versão do arquivo de testes não suportado."
                    )
            elif type(version) is not int or version not in (1, 2, 3):
                raise ValueError("Versão do cadastro de testes não suportada.")

            raw_tests = payload.get("tests")
            if not isinstance(raw_tests, list) or not raw_tests:
                raise ValueError(
                    "O arquivo deve conter uma lista tests com pelo menos um teste."
                )
            context = payload.get("context", {})
            if not isinstance(context, dict):
                raise ValueError("O contexto de execução deve ser um objeto JSON.")
            synchronize_start = context.get("synchronize_start", False)
            if not isinstance(synchronize_start, bool):
                raise ValueError("A sincronização de início deve ser true ou false.")

            definitions: list[TestDefinition] = []
            test_ids: set[str] = set()
            for raw_test in raw_tests:
                if not isinstance(raw_test, dict):
                    raise ValueError("Cada teste deve ser um objeto JSON.")
                raw_cases = raw_test.get("cases")
                if isinstance(raw_cases, list) and any(
                    not isinstance(case, dict) for case in raw_cases
                ):
                    raise ValueError("Cada caso deve ser um objeto JSON.")
                definition = TestDefinition.from_dict(raw_test)
                if definition.id in test_ids:
                    raise ValueError(
                        "O arquivo contém identificadores de teste repetidos."
                    )
                case_ids = [case.id for case in definition.cases]
                if len(case_ids) != len(set(case_ids)):
                    raise ValueError("Um teste contém identificadores de caso repetidos.")
                test_ids.add(definition.id)
                definitions.append(definition)
            return TestFileContext(definitions, synchronize_start)
        except (OSError, KeyError, TypeError, ValueError, OverflowError) as exc:
            raise TestRepositoryError(
                f"Não foi possível importar {self.path}: {exc}"
            ) from exc

    def save_test_file(self, context: TestFileContext) -> None:
        payload = {
            "format": "http-tester-tests",
            "version": 1,
            "context": {"synchronize_start": context.synchronize_start},
            "tests": [definition.to_dict() for definition in context.definitions],
        }
        self._save_payload(payload)

    def _save_payload(self, payload: dict[str, Any]) -> None:
        temporary_path = self.path.with_suffix(self.path.suffix + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            temporary_path.replace(self.path)
        except OSError as exc:
            raise TestRepositoryError(
                f"Não foi possível salvar {self.path}: {exc}"
            ) from exc
