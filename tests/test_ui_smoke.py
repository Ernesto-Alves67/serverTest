import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from http_tester.ui.main_window import MainWindow  # noqa: E402
from http_tester.repositories.test_repository import JsonTestRepository  # noqa: E402
from http_tester.models.request_case import RequestCase  # noqa: E402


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
