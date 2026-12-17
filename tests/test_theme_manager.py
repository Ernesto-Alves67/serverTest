import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtGui import QPalette, QPixmap  # noqa: E402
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


def test_invalid_saved_theme_falls_back_to_grafite(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    settings = _settings(tmp_path / "theme.ini")
    settings.setValue(ThemeManager.SETTINGS_KEY, "tema-removido")
    manager = ThemeManager(app, settings)

    manager.apply_saved()

    assert manager.current_theme is AppTheme.GRAFITE_DARK
    assert app.palette().color(QPalette.ColorRole.Window).name() == "#171717"
    assert "#5E9EFF" in app.styleSheet()


@pytest.mark.parametrize("theme", list(AppTheme))
def test_indicator_images_are_available_outside_the_project_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, theme: AppTheme,
) -> None:
    app = QApplication.instance() or QApplication([])
    manager = ThemeManager(app, _settings(tmp_path / "theme.ini"))
    monkeypatch.chdir(tmp_path)

    manager.apply(theme, persist=False)

    assert not QPixmap(":/http-tester/icons/app.svg").isNull()
    for icon_name in ("arrow-down", "arrow-up", "check-dark", "check-light"):
        icon = QPixmap(f":/http-tester/icons/{icon_name}.svg")
        assert not icon.isNull()
        assert icon.width() == icon.height() == 16
