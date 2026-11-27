from __future__ import annotations

import json
from pathlib import Path

from http_tester.models.test_definition import TestDefinition


class TestRepositoryError(RuntimeError):
    pass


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
