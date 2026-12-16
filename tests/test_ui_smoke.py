import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox  # noqa: E402

from http_tester.ui.main_window import MainWindow  # noqa: E402
from http_tester.repositories.test_repository import JsonTestRepository  # noqa: E402
from http_tester.models.request_case import RequestCase  # noqa: E402
from http_tester.ui.test_controller import RunState  # noqa: E402


def test_main_window_can_be_created(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(JsonTestRepository(tmp_path / "tests.json"))

    assert window.windowTitle() == "Testador de Concorrência HTTP"
    assert not window.start_button.isEnabled()
    assert window.new_button.isEnabled()
    assert not window.stop_button.isEnabled()
    assert window.summary_content.isHidden()
    assert window.main_tabs.count() == 2
    assert window.main_tabs.tabText(0) == "Testes"
    assert window.main_tabs.tabText(1) == "Preferências"
    assert window.theme_combo.count() == 2

    window.summary_toggle.setChecked(True)
    app.processEvents()

    assert not window.summary_content.isHidden()

    window.close()
    app.processEvents()


def test_editor_controls_and_cancel_restore_browsing(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(JsonTestRepository(tmp_path / "tests.json"))
    try:
        window._new_definition()
        assert window.config_tabs.isEnabled()
        assert window.save_button.isEnabled()
        assert window.add_case_button.isEnabled()
        assert not window.test_list.isEnabled()
        assert not window.edit_case_button.isEnabled()

        window.cases_tree.setCurrentItem(window.cases_tree.topLevelItem(0))
        assert window.edit_case_button.isEnabled()
        assert window.duplicate_case_button.isEnabled()
        assert window.delete_case_button.isEnabled()

        window._cancel_editing()
        assert window.test_list.isEnabled()
        assert window.new_button.isEnabled()
        assert not window.config_tabs.isEnabled()
        assert not window.save_button.isEnabled()

        window._new_definition()
        window._save_definition()
        assert window.start_button.isEnabled()
        assert window.edit_button.isEnabled()
        selected_id = window.test_list.selected_id()
        window._refresh_definition_views(checked_ids=set())
        assert window.test_list.selected_id() == selected_id
        assert window.test_list.checked_ids() == set()

        window._edit_definition()
        window.name_edit.setText("Nome alterado sem salvar")
        window._cancel_editing()
        assert window.name_edit.text() == "Novo teste"

        # Atualiza apenas o estado, sem iniciar requisições ou uma thread de trabalho.
        for state in (RunState.RUNNING, RunState.CANCELLING, RunState.IDLE):
            window._execution_controller._set_state(state)
            assert window.test_list.isEnabled() is (state is RunState.IDLE)
            assert window.stop_button.isEnabled() is (state is RunState.RUNNING)
            assert not window.config_tabs.isEnabled()
    finally:
        window._execution_controller._set_state(RunState.IDLE)
        window.close()
        app.processEvents()


def test_case_count_drives_request_total(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(JsonTestRepository(tmp_path / "tests.json"))
    window._new_definition()

    window._form_cases.extend(
        RequestCase.create(name=f"arquivo-{index}", body=str(index))
        for index in range(2, 6)
    )
    window._refresh_cases_tree()

    assert window.cases_tree.topLevelItemCount() == 5
    assert window.total_spin.value() == 5
    assert window.concurrency_spin.maximum() == 5

    window.close()
    app.processEvents()


def test_continuous_repetition_controls_toggle_finite_repetitions(
    tmp_path: Path,
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(JsonTestRepository(tmp_path / "tests.json"))
    window._new_definition()

    window.continuous_repetition_check.setChecked(True)
    app.processEvents()

    assert not window.repetitions_spin.isEnabled()
    assert window.repetition_interval_spin.isEnabled()
    assert window.repetition_interval_spin.value() == 2.0
    config = window._build_test_config()
    assert config.repeat_until_stopped is True
    assert config.repetition_interval_ms == 2_000

    window.close()
    app.processEvents()


def test_file_buttons_round_trip_request_context_above_configuration_panels(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = QApplication.instance() or QApplication([])
    repository = JsonTestRepository(tmp_path / "data" / "tests.json")
    window = MainWindow(repository)
    path = tmp_path / "requests.json"
    try:
        assert window.import_tests_button.isEnabled()
        assert not window.export_tests_button.isEnabled()
        window._new_definition()
        assert not window.import_tests_button.isEnabled()
        window._save_definition()
        assert window.export_tests_button.isEnabled()
        window.global_sync_check.setChecked(True)
        saved_theme = window._theme_manager.current_theme
        monkeypatch.setattr(QFileDialog, "exec", lambda _self: 1)
        monkeypatch.setattr(QFileDialog, "selectedFiles", lambda _self: [str(path)])

        window.export_tests_button.click()

        assert path.exists()
        window.global_sync_check.setChecked(False)
        monkeypatch.setattr(
            QFileDialog, "getOpenFileName", lambda *args: (str(path), "")
        )
        window.import_tests_button.click()

        assert window.test_list.topLevelItemCount() == 2
        assert len(window.test_list.checked_ids()) == 2
        assert window.global_sync_check.isChecked()
        assert window._theme_manager.current_theme is saved_theme
        assert len(repository.list_all()) == 2

        window.show()
        app.processEvents()
        button_position = window.import_tests_button.mapTo(window, QPoint())
        panel_position = window.test_list.parentWidget().mapTo(window, QPoint())
        assert button_position.y() < panel_position.y()

        window._execution_controller._set_state(RunState.RUNNING)
        assert not window.import_tests_button.isEnabled()
        assert not window.export_tests_button.isEnabled()
    finally:
        window._execution_controller._set_state(RunState.IDLE)
        window.close()
        app.processEvents()


def test_cancelled_file_dialogs_leave_tests_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = QApplication.instance() or QApplication([])
    repository = JsonTestRepository(tmp_path / "tests.json")
    window = MainWindow(repository)
    try:
        window._new_definition()
        window._save_definition()
        saved_bytes = repository.path.read_bytes()
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: ("", ""))
        monkeypatch.setattr(QFileDialog, "exec", lambda _self: 0)

        window.import_tests_button.click()
        window.export_tests_button.click()

        assert window.test_list.topLevelItemCount() == 1
        assert repository.path.read_bytes() == saved_bytes
    finally:
        window.close()
        app.processEvents()


def test_failed_import_shows_error_without_changing_execution_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(JsonTestRepository(tmp_path / "tests.json"))
    messages: list[str] = []
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", lambda *args: (str(tmp_path / "missing.json"), "")
    )
    monkeypatch.setattr(
        QMessageBox, "critical", lambda _parent, _title, message: messages.append(message)
    )
    try:
        window.global_sync_check.setChecked(True)

        window.import_tests_button.click()

        assert len(messages) == 1
        assert "Não foi possível importar" in messages[0]
        assert window.global_sync_check.isChecked()
        assert window.test_list.topLevelItemCount() == 0
    finally:
        window.close()
        app.processEvents()


def test_export_write_failure_is_reported_without_changing_saved_tests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = QApplication.instance() or QApplication([])
    repository = JsonTestRepository(tmp_path / "tests.json")
    window = MainWindow(repository)
    blocked_parent = tmp_path / "blocked"
    blocked_parent.write_text("Não é um diretório", encoding="utf-8")
    messages: list[str] = []
    monkeypatch.setattr(QFileDialog, "exec", lambda _self: 1)
    monkeypatch.setattr(
        QFileDialog, "selectedFiles", lambda _self: [str(blocked_parent / "export.json")]
    )
    monkeypatch.setattr(
        QMessageBox, "critical", lambda _parent, _title, message: messages.append(message)
    )
    try:
        window._new_definition()
        window._save_definition()
        saved_bytes = repository.path.read_bytes()

        window.export_tests_button.click()

        assert len(messages) == 1
        assert "Não foi possível salvar" in messages[0]
        assert repository.path.read_bytes() == saved_bytes
        assert window.test_list.topLevelItemCount() == 1
    finally:
        window.close()
        app.processEvents()
