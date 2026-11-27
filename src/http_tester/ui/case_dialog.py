from __future__ import annotations

import json

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from http_tester.models.request_case import RequestCase


class CaseDialog(QDialog):
    def __init__(
        self,
        parent: QWidget | None = None,
        request_case: RequestCase | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Editar caso" if request_case else "Novo caso")
        self.resize(720, 560)
        self._original = request_case
        self._result: RequestCase | None = None

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name_edit = QLineEdit(request_case.name if request_case else "")
        self.name_edit.setPlaceholderText("Ex.: arquivo-A.xml")
        form.addRow("Nome do caso:", self.name_edit)
        self.url_edit = QLineEdit(request_case.url or "" if request_case else "")
        self.url_edit.setPlaceholderText("Em branco usa a URL padrão do teste")
        form.addRow("URL específica:", self.url_edit)
        layout.addLayout(form)

        layout.addWidget(QLabel("Headers adicionais ou substitutos (JSON):"))
        self.headers_edit = QPlainTextEdit(
            json.dumps(
                request_case.headers if request_case else {},
                ensure_ascii=False,
                indent=2,
            )
        )
        layout.addWidget(self.headers_edit)

        body_header = QHBoxLayout()
        self.default_body_check = QCheckBox("Usar body padrão do teste")
        self.default_body_check.setChecked(
            request_case is not None and request_case.body is None
        )
        self.format_button = QPushButton("Formatar JSON")
        body_header.addWidget(self.default_body_check)
        body_header.addStretch()
        body_header.addWidget(self.format_button)
        layout.addLayout(body_header)
        self.body_edit = QPlainTextEdit(
            "" if request_case is None or request_case.body is None else request_case.body
        )
        self.body_edit.setPlaceholderText("Body enviado somente por este caso")
        layout.addWidget(self.body_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        layout.addWidget(buttons)
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        self.format_button.clicked.connect(self._format_json)
        self.default_body_check.toggled.connect(self.body_edit.setDisabled)
        self.body_edit.setDisabled(self.default_body_check.isChecked())

    @property
    def request_case(self) -> RequestCase | None:
        return self._result

    def _validate_and_accept(self) -> None:
        try:
            raw_headers = json.loads(self.headers_edit.toPlainText().strip() or "{}")
            if not isinstance(raw_headers, dict):
                raise ValueError("Headers do caso deve ser um objeto JSON.")
            headers: dict[str, str] = {}
            for name, value in raw_headers.items():
                if not isinstance(name, str):
                    raise ValueError("Todo nome de header deve ser texto.")
                if isinstance(value, (dict, list)) or value is None:
                    raise ValueError(
                        f"O valor do header {name!r} deve ser escalar."
                    )
                headers[name] = str(value)
            name = self.name_edit.text().strip()
            body = (
                None
                if self.default_body_check.isChecked()
                else self.body_edit.toPlainText()
            )
            if self._original is None:
                self._result = RequestCase.create(
                    name=name,
                    url=self.url_edit.text().strip() or None,
                    headers=headers,
                    body=body,
                )
            else:
                self._result = RequestCase(
                    id=self._original.id,
                    name=name,
                    url=self.url_edit.text().strip() or None,
                    headers=headers,
                    body=body,
                )
        except (ValueError, json.JSONDecodeError) as exc:
            QMessageBox.warning(self, "Caso inválido", str(exc))
            return
        self.accept()

    def _format_json(self) -> None:
        body = self.body_edit.toPlainText().strip()
        if not body:
            return
        try:
            value = json.loads(body)
        except json.JSONDecodeError as exc:
            QMessageBox.warning(
                self,
                "JSON inválido",
                f"Linha {exc.lineno}, coluna {exc.colno}: {exc.msg}",
            )
            return
        self.body_edit.setPlainText(json.dumps(value, ensure_ascii=False, indent=2))

