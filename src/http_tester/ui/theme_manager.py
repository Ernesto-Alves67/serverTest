from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from http_tester.ui import icons_rc  # noqa: F401 - registra os recursos Qt embutidos


class AppTheme(str, Enum):
    GRAFITE_DARK = "grafite_dark"
    JETBRAINS_DARK = "jetbrains_dark"

    @property
    def display_name(self) -> str:
        return {
            AppTheme.GRAFITE_DARK: "Grafite escuro",
            AppTheme.JETBRAINS_DARK: "JetBrains escuro",
        }[self]

    @classmethod
    def from_value(cls, value: object) -> "AppTheme":
        try:
            return cls(str(value))
        except ValueError:
            return cls.GRAFITE_DARK


@dataclass(frozen=True, slots=True)
class _ThemeTokens:
    window: str
    panel: str
    elevated: str
    control: str
    border: str
    border_strong: str
    text: str
    muted: str
    disabled: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_text: str
    focus: str
    selection: str
    selection_text: str
    danger: str
    danger_hover: str
    danger_pressed: str
    alternate_row: str
    primary_background: str
    primary_hover: str
    primary_pressed: str


_THEMES = {
    AppTheme.GRAFITE_DARK: _ThemeTokens(
        window="#171717",
        panel="#1F1F1F",
        elevated="#272727",
        control="#212121",
        border="#383838",
        border_strong="#4A4A4A",
        text="#F2F2F2",
        muted="#A3A3A3",
        disabled="#707070",
        accent="#5E9EFF",
        accent_hover="#77ADFF",
        accent_pressed="#4789EA",
        accent_text="#0F1720",
        focus="#5E9EFF",
        selection="#2E5F9E",
        selection_text="#FFFFFF",
        danger="#D95D68",
        danger_hover="#EA6B76",
        danger_pressed="#BF4C57",
        alternate_row="#242424",
        primary_background="#5E9EFF",
        primary_hover="#77ADFF",
        primary_pressed="#4789EA",
    ),
    AppTheme.JETBRAINS_DARK: _ThemeTokens(
        window="#000000",
        panel="#19191C",
        elevated="#232327",
        control="#1D1D21",
        border="#343434",
        border_strong="#56565C",
        text="#FFFFFF",
        muted="#B3B3B3",
        disabled="#767676",
        accent="#7B61FF",
        accent_hover="#846FFF",
        accent_pressed="#6B57FF",
        accent_text="#FFFFFF",
        focus="#18A3FA",
        selection="#2E106A",
        selection_text="#FFFFFF",
        danger="#F31199",
        danger_hover="#FF318C",
        danger_pressed="#C80E7D",
        alternate_row="#202024",
        primary_background=(
            "qlineargradient(x1:0, y1:0, x2:1, y2:0, "
            "stop:0 #7B61FF, stop:1 #F31199)"
        ),
        primary_hover=(
            "qlineargradient(x1:0, y1:0, x2:1, y2:0, "
            "stop:0 #846FFF, stop:1 #FF318C)"
        ),
        primary_pressed=(
            "qlineargradient(x1:0, y1:0, x2:1, y2:0, "
            "stop:0 #6B57FF, stop:1 #C80E7D)"
        ),
    ),
}


class ThemeManager:
    SETTINGS_KEY = "appearance/theme"

    def __init__(
        self,
        application: QApplication,
        settings: QSettings | None = None,
    ) -> None:
        self._application = application
        self._settings = settings if settings is not None else QSettings()
        self._current_theme = AppTheme.GRAFITE_DARK

    @property
    def current_theme(self) -> AppTheme:
        return self._current_theme

    def saved_theme(self) -> AppTheme:
        return AppTheme.from_value(
            self._settings.value(self.SETTINGS_KEY, AppTheme.GRAFITE_DARK.value)
        )

    def apply_saved(self) -> AppTheme:
        return self.apply(self.saved_theme(), persist=False)

    def apply(self, theme: AppTheme, *, persist: bool = True) -> AppTheme:
        tokens = _THEMES[theme]
        self._application.setStyle("Fusion")
        self._application.setPalette(_build_palette(tokens))
        self._application.setStyleSheet(_build_stylesheet(tokens))
        self._current_theme = theme
        if persist:
            self._settings.setValue(self.SETTINGS_KEY, theme.value)
            self._settings.sync()
        return theme


def _build_palette(tokens: _ThemeTokens) -> QPalette:
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: tokens.window,
        QPalette.ColorRole.WindowText: tokens.text,
        QPalette.ColorRole.Base: tokens.control,
        QPalette.ColorRole.AlternateBase: tokens.alternate_row,
        QPalette.ColorRole.ToolTipBase: tokens.elevated,
        QPalette.ColorRole.ToolTipText: tokens.text,
        QPalette.ColorRole.Text: tokens.text,
        QPalette.ColorRole.Button: tokens.elevated,
        QPalette.ColorRole.ButtonText: tokens.text,
        QPalette.ColorRole.BrightText: tokens.text,
        QPalette.ColorRole.Highlight: tokens.selection,
        QPalette.ColorRole.HighlightedText: tokens.selection_text,
        QPalette.ColorRole.Link: tokens.accent,
        QPalette.ColorRole.LinkVisited: tokens.accent_hover,
        QPalette.ColorRole.PlaceholderText: tokens.muted,
    }
    for role, color in roles.items():
        palette.setColor(role, QColor(color))
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(tokens.disabled))
    return palette


def _build_stylesheet(tokens: _ThemeTokens) -> str:
    check_icon = "check-light.svg"
    if QColor(tokens.accent_text).lightness() < 128:
        check_icon = "check-dark.svg"
    return f"""
QWidget {{
    color: {tokens.text};
    background-color: {tokens.window};
    selection-background-color: {tokens.selection};
    selection-color: {tokens.selection_text};
}}

QMainWindow, QDialog {{
    background-color: {tokens.window};
}}

QLabel {{
    background-color: transparent;
}}

QLabel:disabled, QCheckBox:disabled, QToolButton:disabled {{
    color: {tokens.disabled};
}}

QLabel#preferencesTitle {{
    color: {tokens.text};
    font-size: 22px;
    font-weight: 700;
}}

QLabel#secondaryText {{
    color: {tokens.muted};
}}

QGroupBox {{
    background-color: {tokens.panel};
    border: 1px solid {tokens.border};
    border-radius: 7px;
    margin-top: 9px;
    padding: 12px 8px 8px 8px;
    font-weight: 600;
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
    color: {tokens.text};
    background-color: {tokens.panel};
}}

QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {tokens.control};
    color: {tokens.text};
    border: 1px solid {tokens.border};
    border-radius: 5px;
    padding: 5px 7px;
}}

QLineEdit:hover, QPlainTextEdit:hover, QTextEdit:hover,
QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{
    border-color: {tokens.border_strong};
}}

QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border: 1px solid {tokens.focus};
}}

QLineEdit:read-only, QPlainTextEdit:read-only, QTextEdit:read-only,
QSpinBox:read-only {{
    background-color: {tokens.panel};
}}

QComboBox::drop-down {{
    border: 0;
    width: 24px;
}}

QComboBox {{
    padding-right: 28px;
}}

QComboBox::down-arrow {{
    image: url(:/http-tester/icons/arrow-down.svg);
    width: 14px;
    height: 14px;
}}

QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    image: url(:/http-tester/icons/arrow-up.svg);
    width: 10px;
    height: 10px;
}}

QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    image: url(:/http-tester/icons/arrow-down.svg);
    width: 10px;
    height: 10px;
}}

QComboBox QAbstractItemView {{
    background-color: {tokens.elevated};
    color: {tokens.text};
    border: 1px solid {tokens.border_strong};
    selection-background-color: {tokens.selection};
    selection-color: {tokens.selection_text};
    outline: 0;
}}

QPushButton, QToolButton {{
    background-color: {tokens.elevated};
    color: {tokens.text};
    border: 1px solid {tokens.border};
    border-radius: 5px;
    padding: 6px 11px;
}}

QPushButton:hover, QToolButton:hover {{
    background-color: {tokens.control};
    border-color: {tokens.border_strong};
}}

QPushButton:pressed, QToolButton:pressed {{
    background-color: {tokens.panel};
}}

QPushButton:disabled, QToolButton:disabled {{
    color: {tokens.disabled};
    background-color: {tokens.panel};
    border-color: {tokens.border};
}}

QPushButton#primaryAction {{
    color: {tokens.accent_text};
    background: {tokens.primary_background};
    border-color: {tokens.accent};
    font-weight: 600;
}}

QPushButton#primaryAction:hover {{
    background: {tokens.primary_hover};
    border-color: {tokens.accent_hover};
}}

QPushButton#primaryAction:pressed {{
    background: {tokens.primary_pressed};
    border-color: {tokens.accent_pressed};
}}

QPushButton#primaryAction:disabled {{
    color: {tokens.disabled};
    background: {tokens.panel};
    border-color: {tokens.border};
}}

QPushButton#dangerAction {{
    color: {tokens.text};
    border-color: {tokens.danger};
}}

QPushButton#dangerAction:hover {{
    background-color: {tokens.danger_hover};
    border-color: {tokens.danger_hover};
    color: #FFFFFF;
}}

QPushButton#dangerAction:pressed {{
    background-color: {tokens.danger_pressed};
    border-color: {tokens.danger_pressed};
}}

QPushButton#dangerAction:disabled {{
    color: {tokens.disabled};
    background-color: {tokens.panel};
    border-color: {tokens.border};
}}

QCheckBox {{
    spacing: 7px;
    background-color: transparent;
}}

QCheckBox::indicator, QAbstractItemView::indicator {{
    width: 15px;
    height: 15px;
    border: 1px solid {tokens.border_strong};
    border-radius: 3px;
    background-color: {tokens.control};
    image: none;
}}

QCheckBox::indicator:hover, QAbstractItemView::indicator:hover {{
    border-color: {tokens.focus};
}}

QCheckBox::indicator:checked, QAbstractItemView::indicator:checked {{
    background-color: {tokens.accent};
    border-color: {tokens.accent};
    image: url(:/http-tester/icons/{check_icon});
}}

QCheckBox::indicator:disabled, QAbstractItemView::indicator:disabled {{
    background-color: {tokens.panel};
    border-color: {tokens.border};
}}

QCheckBox::indicator:checked:disabled,
QAbstractItemView::indicator:checked:disabled {{
    background-color: {tokens.border_strong};
    image: url(:/http-tester/icons/check-light.svg);
}}

QTabWidget::pane {{
    background-color: {tokens.panel};
    border: 1px solid {tokens.border};
    border-radius: 5px;
    top: -1px;
}}

QTabBar::tab {{
    background-color: {tokens.panel};
    color: {tokens.muted};
    border: 1px solid {tokens.border};
    padding: 7px 13px;
    margin-right: 2px;
}}

QTabBar::tab:selected {{
    color: {tokens.text};
    border-bottom: 2px solid {tokens.accent};
}}

QTabBar::tab:hover:!selected {{
    color: {tokens.text};
    background-color: {tokens.elevated};
}}

QTabWidget#mainTabs::pane {{
    border: 0;
    background-color: {tokens.window};
}}

QTabBar#mainTabBar::tab {{
    min-width: 110px;
    padding: 9px 18px;
    font-weight: 600;
}}

QTableView, QTreeView, QListView, QTreeWidget {{
    background-color: {tokens.control};
    alternate-background-color: {tokens.alternate_row};
    color: {tokens.text};
    border: 1px solid {tokens.border};
    border-radius: 5px;
    gridline-color: {tokens.border};
    outline: 0;
}}

QTableView::item, QTreeView::item, QListView::item {{
    padding: 4px;
}}

QTableView::item:selected, QTreeView::item:selected, QListView::item:selected {{
    background-color: {tokens.selection};
    color: {tokens.selection_text};
}}

QHeaderView::section {{
    background-color: {tokens.elevated};
    color: {tokens.text};
    border: 0;
    border-right: 1px solid {tokens.border};
    border-bottom: 1px solid {tokens.border};
    padding: 6px;
    font-weight: 600;
}}

QScrollBar:vertical {{
    background: {tokens.panel};
    width: 12px;
    margin: 0;
}}

QScrollBar:horizontal {{
    background: {tokens.panel};
    height: 12px;
    margin: 0;
}}

QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
    background: {tokens.border_strong};
    border-radius: 5px;
    min-height: 24px;
    min-width: 24px;
}}

QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {{
    background: {tokens.muted};
}}

QScrollBar::add-line, QScrollBar::sub-line,
QScrollBar::add-page, QScrollBar::sub-page {{
    background: transparent;
    border: 0;
}}

QSplitter::handle {{
    background-color: {tokens.border};
}}

QSplitter::handle:hover {{
    background-color: {tokens.focus};
}}

QStatusBar {{
    background-color: {tokens.panel};
    color: {tokens.muted};
    border-top: 1px solid {tokens.border};
}}

QToolTip {{
    background-color: {tokens.elevated};
    color: {tokens.text};
    border: 1px solid {tokens.border_strong};
    padding: 4px;
}}
"""
