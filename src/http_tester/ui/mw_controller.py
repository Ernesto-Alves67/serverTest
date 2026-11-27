from __future__ import annotations

from collections.abc import Sequence
from time import perf_counter

from http_tester.models.request_case import RequestCase
from http_tester.models.request_config import RequestConfig
from http_tester.models.request_result import RequestResult
from http_tester.models.test_config import TestConfig
from http_tester.models.test_definition import TestDefinition
from http_tester.models.test_summary import TestSummary
from http_tester.repositories.test_repository import (
    JsonTestRepository,
    TestRepositoryError,
)
from http_tester.statistics.statistics_calculator import StatisticsCalculator


class MainWindowController:
    """Estado e operações da tela principal que não dependem de widgets."""

    def __init__(self, repository: JsonTestRepository) -> None:
        self._repository = repository
        self._definitions: list[TestDefinition] = []
        self._planned_by_test: dict[str, int | None] = {}
        self._started_counter = 0.0

    @property
    def definitions(self) -> list[TestDefinition]:
        return list(self._definitions)

    def load_definitions(self) -> list[TestDefinition]:
        try:
            self._definitions = self._repository.list_all()
        except TestRepositoryError:
            self._definitions = []
            raise
        return self.definitions

    def definition_by_id(self, test_id: str) -> TestDefinition | None:
        return next(
            (item for item in self._definitions if item.id == test_id),
            None,
        )

    def selected_definitions(self, test_ids: set[str]) -> list[TestDefinition]:
        return [item for item in self._definitions if item.id in test_ids]

    def save_definition(
        self,
        *,
        definition_id: str | None,
        request: RequestConfig,
        execution: TestConfig,
        cases: Sequence[RequestCase],
    ) -> TestDefinition:
        if definition_id is None:
            definition = TestDefinition.create(
                request,
                execution,
                list(cases),
            )
            updated = [*self._definitions, definition]
        else:
            if self.definition_by_id(definition_id) is None:
                raise ValueError("O teste editado não existe mais.")
            definition = TestDefinition(
                id=definition_id,
                request=request,
                execution=execution,
                cases=tuple(cases),
            )
            updated = [
                definition if item.id == definition_id else item
                for item in self._definitions
            ]
        self._persist(updated)
        return definition

    def duplicate_definition(self, test_id: str) -> TestDefinition:
        source = self.definition_by_id(test_id)
        if source is None:
            raise ValueError("Selecione um teste existente para duplicar.")
        duplicate = source.duplicate()
        self._persist([*self._definitions, duplicate])
        return duplicate

    def delete_definition(self, test_id: str) -> TestDefinition:
        definition = self.definition_by_id(test_id)
        if definition is None:
            raise ValueError("O teste selecionado não existe mais.")
        self._persist([item for item in self._definitions if item.id != test_id])
        return definition

    def begin_execution(self, definitions: Sequence[TestDefinition]) -> None:
        self._planned_by_test = {
            item.id: item.execution.total_planned for item in definitions
        }
        self._started_counter = perf_counter()

    def clear_execution(self) -> None:
        self._planned_by_test.clear()
        self._started_counter = 0.0

    def calculate_summary(
        self,
        results: Sequence[RequestResult],
        *,
        test_id: str = "",
    ) -> TestSummary:
        filtered_results = (
            [result for result in results if result.test_id == test_id]
            if test_id
            else list(results)
        )
        if test_id:
            planned = self._planned_by_test.get(test_id, 0)
        else:
            planned_values = tuple(self._planned_by_test.values())
            planned = (
                None
                if any(value is None for value in planned_values)
                else sum(value for value in planned_values if value is not None)
            )
        elapsed_seconds = (
            perf_counter() - self._started_counter
            if self._started_counter > 0
            else 0.0
        )
        return StatisticsCalculator.calculate(
            filtered_results,
            planned=planned,
            elapsed_seconds=elapsed_seconds,
        )

    def _persist(self, definitions: list[TestDefinition]) -> None:
        self._repository.save_all(definitions)
        self._definitions = definitions
