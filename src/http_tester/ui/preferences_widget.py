from __future__ import annotations

from PySide6.QtCore import Signal, Slot
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from http_tester.ui.theme_manager import AppTheme


class PreferencesWidget(QWidget):
    theme_changed = Signal(object)

    _DESCRIPTIONS = {
        AppTheme.GRAFITE_DARK: (
            "Interface neutra, com contraste suave e realces azuis discretos."
        ),
        AppTheme.JETBRAINS_DARK: (
            "Fundo preto e realces em azul, roxo e rosa inspirados na JetBrains."
        ),
    }

    def __init__(self, current_theme: AppTheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Preferências")
        title.setObjectName("preferencesTitle")
        layout.addWidget(title)

        introduction = QLabel(
            "Personalize a aparência da aplicação. As alterações são aplicadas "
            "imediatamente e mantidas nas próximas execuções."
        )
        introduction.setWordWrap(True)
        introduction.setObjectName("secondaryText")
        layout.addWidget(introduction)

        appearance_group = QGroupBox("Aparência")
        form = QFormLayout(appearance_group)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)

        self.theme_combo = QComboBox()
        self.theme_combo.setMinimumWidth(240)
        for theme in AppTheme:
            self.theme_combo.addItem(theme.display_name, theme.value)
        current_index = self.theme_combo.findData(current_theme.value)
        self.theme_combo.setCurrentIndex(max(current_index, 0))
        form.addRow("Tema da interface:", self.theme_combo)

        self.theme_description = QLabel()
        self.theme_description.setWordWrap(True)
        self.theme_description.setObjectName("secondaryText")
        form.addRow("", self.theme_description)
        layout.addWidget(appearance_group)
        layout.addStretch()

        self.theme_combo.currentIndexChanged.connect(self._theme_selected)
        self._update_description(current_theme)

    @Slot(int)
    def _theme_selected(self, index: int) -> None:
        theme = AppTheme.from_value(self.theme_combo.itemData(index))
        self._update_description(theme)
        self.theme_changed.emit(theme)

    def _update_description(self, theme: AppTheme) -> None:
        self.theme_description.setText(self._DESCRIPTIONS[theme])
