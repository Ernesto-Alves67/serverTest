from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from http_tester.models.request_result import RequestResult


class ResultsTableModel(QAbstractTableModel):
    HEADERS = (
        "Teste",
        "Caso",
        "Req",
        "Repetição",
        "Início",
        "Tempo (ms)",
        "Método",
        "URL",
        "HTTP Status",
        "Bytes",
        "Estado",
    )

    def __init__(self) -> None:
        super().__init__()
        self._results: list[RequestResult] = []

    @property
    def results(self) -> list[RequestResult]:
        return list(self._results)

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._results)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.HEADERS)

    def headerData(  # noqa: N802
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object | None:
        if (
            role == Qt.ItemDataRole.DisplayRole
            and orientation == Qt.Orientation.Horizontal
            and 0 <= section < len(self.HEADERS)
        ):
            return self.HEADERS[section]
        return None

    def data(
        self,
        index: QModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object | None:
        if not index.isValid() or not 0 <= index.row() < len(self._results):
            return None
        result = self._results[index.row()]
        column = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            values: tuple[object, ...] = (
                result.test_name or "-",
                result.case_name or "-",
                result.sequence,
                result.repetition,
                result.started_at.strftime("%H:%M:%S.%f")[:-3],
                f"{result.elapsed_ms:.2f}",
                result.method.value,
                result.url,
                result.status_label,
                result.response_size_bytes,
                result.state_label,
            )
            return values[column]

        if role == Qt.ItemDataRole.TextAlignmentRole:
            if column in {2, 3, 5, 8, 9}:
                return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter

        if role == Qt.ItemDataRole.ToolTipRole:
            if result.exception_message:
                return result.exception_message
            if column == 7:
                return result.url
        return None

    def append_result(self, result: RequestResult) -> None:
        row = len(self._results)
        self.beginInsertRows(QModelIndex(), row, row)
        self._results.append(result)
        self.endInsertRows()

    def result_at(self, row: int) -> RequestResult | None:
        if 0 <= row < len(self._results):
            return self._results[row]
        return None

    def clear(self) -> None:
        self.beginResetModel()
        self._results.clear()
        self.endResetModel()
