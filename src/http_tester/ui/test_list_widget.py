from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTreeWidget, QTreeWidgetItem

from http_tester.models.test_definition import TestDefinition
from http_tester.models.test_execution_result import TestExecutionState


class TestListWidget(QTreeWidget):
    ID_ROLE = Qt.ItemDataRole.UserRole

    def __init__(self) -> None:
        super().__init__()
        self.setColumnCount(5)
        self.setHeaderLabels(("Executar", "Teste", "Método", "URL", "Estado"))
        self.setRootIsDecorated(False)
        self.setAlternatingRowColors(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        header = self.header()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

    def set_definitions(
        self,
        definitions: list[TestDefinition],
        *,
        checked_ids: set[str] | None = None,
        selected_id: str | None = None,
    ) -> None:
        checked_ids = checked_ids or set()
        self.clear()
        for definition in definitions:
            item = QTreeWidgetItem(
                (
                    "",
                    definition.name,
                    definition.request.method.value,
                    definition.request.url,
                    TestExecutionState.STOPPED.value,
                )
            )
            item.setData(0, self.ID_ROLE, definition.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                0,
                Qt.CheckState.Checked
                if definition.id in checked_ids
                else Qt.CheckState.Unchecked,
            )
            self.addTopLevelItem(item)
            if definition.id == selected_id:
                self.setCurrentItem(item)

    def selected_id(self) -> str | None:
        item = self.currentItem()
        return str(item.data(0, self.ID_ROLE)) if item is not None else None

    def checked_ids(self) -> set[str]:
        checked_ids: set[str] = set()
        for index in range(self.topLevelItemCount()):
            item = self.topLevelItem(index)
            if item.checkState(0) == Qt.CheckState.Checked:
                checked_ids.add(str(item.data(0, self.ID_ROLE)))
        return checked_ids

    def select_id(self, test_id: str) -> None:
        item = self._find_item(test_id)
        if item is not None:
            self.setCurrentItem(item)

    def set_test_state(
        self,
        test_id: str,
        state: TestExecutionState,
        message: str = "",
    ) -> None:
        item = self._find_item(test_id)
        if item is not None:
            item.setText(4, state.value)
            item.setToolTip(4, message)

    def reset_states(self) -> None:
        for index in range(self.topLevelItemCount()):
            self.topLevelItem(index).setText(4, TestExecutionState.STOPPED.value)

    def _find_item(self, test_id: str) -> QTreeWidgetItem | None:
        for index in range(self.topLevelItemCount()):
            item = self.topLevelItem(index)
            if item.data(0, self.ID_ROLE) == test_id:
                return item
        return None

