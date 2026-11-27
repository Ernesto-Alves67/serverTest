import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtGui import QPalette  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from http_tester.ui.theme_manager import AppTheme, ThemeManager  # noqa: E402


def _settings(path: Path) -> QSettings:
    return QSettings(str(path), QSettings.Format.IniFormat)


def test_theme_manager_applies_and_persists_jetbrains_theme(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    settings_path = tmp_path / "theme.ini"
    manager = ThemeManager(app, _settings(settings_path))

    manager.apply(AppTheme.JETBRAINS_DARK)

    assert manager.current_theme is AppTheme.JETBRAINS_DARK
    assert app.palette().color(QPalette.ColorRole.Window).name() == "#000000"
    assert "#7B61FF" in app.styleSheet()
    assert "#F31199" in app.styleSheet()
    assert ThemeManager(app, _settings(settings_path)).saved_theme() is AppTheme.JETBRAINS_DARK


def test_invalid_saved_theme_falls_back_to_codex(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    settings = _settings(tmp_path / "theme.ini")
    settings.setValue(ThemeManager.SETTINGS_KEY, "tema-removido")
    manager = ThemeManager(app, settings)

    manager.apply_saved()

    assert manager.current_theme is AppTheme.CODEX_DARK
    assert app.palette().color(QPalette.ColorRole.Window).name() == "#171717"
    assert "#5E9EFF" in app.styleSheet()
