from __future__ import annotations

import asyncio

from PySide6.QtCore import QObject, Signal, Slot

from http_tester.models.test_definition import TestDefinition
from http_tester.services.multi_test_runner import MultiTestRunner


class TestWorker(QObject):
    result_received = Signal(object)
    test_state_changed = Signal(str, object, str)
    completed = Signal(bool)
    failed = Signal(str)

    def __init__(
        self,
        definitions: list[TestDefinition],
        synchronize_start: bool,
    ) -> None:
        super().__init__()
        self._definitions = definitions
        self._synchronize_start = synchronize_start
        self._runner = MultiTestRunner(
            on_result=self.result_received.emit,
            on_state=self.test_state_changed.emit,
        )

    @Slot()
    def run(self) -> None:
        try:
            asyncio.run(
                self._runner.run(
                    self._definitions,
                    synchronize_start=self._synchronize_start,
                )
            )
        except asyncio.CancelledError:
            pass
        except Exception as exc:  # noqa: BLE001 - encaminhado para a interface
            self.failed.emit(f"{type(exc).__name__}: {exc}")
        finally:
            self.completed.emit(self._runner.is_cancel_requested)

    def cancel(self) -> None:
        # Chamada direta e thread-safe; uma queued slot nao seria processada
        # enquanto asyncio.run ocupa a thread de trabalho.
        self._runner.request_cancel()
