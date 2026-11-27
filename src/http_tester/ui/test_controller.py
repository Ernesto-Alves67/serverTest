from __future__ import annotations

from enum import Enum

from PySide6.QtCore import QObject, QThread, Signal, Slot

from http_tester.models.test_definition import TestDefinition
from http_tester.ui.test_worker import TestWorker


class RunState(str, Enum):
    IDLE = "Ocioso"
    RUNNING = "Executando"
    CANCELLING = "Cancelando"


class TestController(QObject):
    result_received = Signal(object)
    test_state_changed = Signal(str, object, str)
    state_changed = Signal(object)
    run_finished = Signal(bool)
    run_failed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._state = RunState.IDLE
        self._thread: QThread | None = None
        self._worker: TestWorker | None = None
        self._pending_cancelled = False

    @property
    def state(self) -> RunState:
        return self._state

    def start(
        self,
        definitions: list[TestDefinition],
        synchronize_start: bool = False,
    ) -> None:
        if self._state is not RunState.IDLE:
            raise RuntimeError("Ja existe um teste em andamento.")

        thread = QThread(self)
        if not definitions:
            raise ValueError("Selecione pelo menos um teste.")
        worker = TestWorker(definitions, synchronize_start)
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.result_received.connect(self.result_received)
        worker.test_state_changed.connect(self.test_state_changed)
        worker.failed.connect(self._handle_failure)
        worker.completed.connect(self._handle_worker_completed)
        worker.completed.connect(thread.quit)
        worker.completed.connect(worker.deleteLater)
        thread.finished.connect(self._handle_thread_finished)
        thread.finished.connect(thread.deleteLater)

        self._thread = thread
        self._worker = worker
        self._pending_cancelled = False
        self._set_state(RunState.RUNNING)
        thread.start()

    def cancel(self) -> None:
        if self._state is not RunState.RUNNING or self._worker is None:
            return
        self._set_state(RunState.CANCELLING)
        self._worker.cancel()

    @Slot(str)
    def _handle_failure(self, message: str) -> None:
        self.run_failed.emit(message)

    @Slot(bool)
    def _handle_worker_completed(self, cancelled: bool) -> None:
        self._pending_cancelled = cancelled

    @Slot()
    def _handle_thread_finished(self) -> None:
        cancelled = self._pending_cancelled
        self._thread = None
        self._worker = None
        self._set_state(RunState.IDLE)
        self.run_finished.emit(cancelled)

    def _set_state(self, state: RunState) -> None:
        self._state = state
        self.state_changed.emit(state)
