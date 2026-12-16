from __future__ import annotations

import json

from PySide6.QtCore import QModelIndex, QTimer, Qt, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTableView,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from http_tester.models.request_case import RequestCase
from http_tester.models.request_config import HttpMethod, RequestConfig
from http_tester.models.request_result import RequestResult
from http_tester.models.test_config import TestConfig
from http_tester.models.test_definition import TestDefinition
from http_tester.models.test_execution_result import TestExecutionState
from http_tester.models.test_summary import TestSummary
from http_tester.repositories.test_repository import JsonTestRepository, TestRepositoryError
from http_tester.ui.case_dialog import CaseDialog
from http_tester.ui.mw_controller import MainWindowController
from http_tester.ui.preferences_widget import PreferencesWidget
from http_tester.ui.results_table_model import ResultsTableModel
from http_tester.ui.test_controller import RunState, TestController
from http_tester.ui.test_list_widget import TestListWidget
from http_tester.ui.theme_manager import AppTheme, ThemeManager


class MainWindow(QMainWindow):
    def __init__(
        self,
        repository: JsonTestRepository | None = None,
        theme_manager: ThemeManager | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle("Testador de Concorrência HTTP")
        self.resize(1360, 920)

        application = QApplication.instance()
        if application is None:
            raise RuntimeError("MainWindow requer uma QApplication ativa.")
        self._theme_manager = theme_manager or ThemeManager(application)
        if theme_manager is None:
            self._theme_manager.apply_saved()
        self._mw_controller = MainWindowController(repository or JsonTestRepository())
        self._execution_controller = TestController()
        self._results_model = ResultsTableModel()
        self._form_cases: list[RequestCase] = []
        self._editing = False
        self._editing_id: str | None = None
        self._close_pending = False

        self._build_ui()
        self._connect_signals()
        self._load_definitions()
        self._set_run_state(RunState.IDLE)
        self._update_summary(TestSummary())

    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        self.setCentralWidget(central)

        self.main_tabs = QTabWidget()
        self.main_tabs.setObjectName("mainTabs")
        self.main_tabs.tabBar().setObjectName("mainTabBar")
        tests_page = QWidget()
        tests_root = QVBoxLayout(tests_page)

        file_actions = QHBoxLayout()
        self.import_tests_button = QPushButton("Importar testes…")
        self.import_tests_button.setToolTip(
            "Carrega um arquivo JSON e acrescenta seus testes ao cadastro."
        )
        self.export_tests_button = QPushButton("Exportar testes…")
        self.export_tests_button.setToolTip(
            "Salva todos os testes cadastrados e a sincronização de início em JSON."
        )
        file_actions.addWidget(self.import_tests_button)
        file_actions.addWidget(self.export_tests_button)
        file_actions.addStretch()
        tests_root.addLayout(file_actions)

        configuration_splitter = QSplitter(Qt.Orientation.Horizontal)
        configuration_splitter.addWidget(self._build_tests_panel())
        configuration_splitter.addWidget(self._build_editor_panel())
        configuration_splitter.setStretchFactor(0, 2)
        configuration_splitter.setStretchFactor(1, 3)
        tests_root.addWidget(configuration_splitter, stretch=3)

        tests_root.addLayout(self._build_execution_controls())
        tests_root.addWidget(self._build_summary_group())
        tests_root.addWidget(self._build_results_panel(), stretch=5)

        self.preferences_widget = PreferencesWidget(
            self._theme_manager.current_theme
        )
        self.theme_combo = self.preferences_widget.theme_combo
        self.main_tabs.addTab(tests_page, "Testes")
        self.main_tabs.addTab(self.preferences_widget, "Preferências")
        root.addWidget(self.main_tabs)
        self.statusBar().showMessage("Pronto")

    def _build_execution_controls(self) -> QHBoxLayout:
        execution_row = QHBoxLayout()
        self.global_sync_check = QCheckBox("Sincronizar início dos testes")
        self.global_sync_check.setToolTip(
            "Todos os testes marcados aguardam uma barreira global antes de iniciar."
        )
        self.start_button = QPushButton("Executar testes selecionados")
        self.start_button.setDefault(True)
        self.start_button.setObjectName("primaryAction")
        self.stop_button = QPushButton("Parar execução")
        self.stop_button.setObjectName("dangerAction")
        self.clear_button = QPushButton("Limpar resultados")
        self.run_state_label = QLabel(RunState.IDLE.value)
        execution_row.addWidget(self.global_sync_check)
        execution_row.addStretch()
        execution_row.addWidget(self.start_button)
        execution_row.addWidget(self.stop_button)
        execution_row.addWidget(self.clear_button)
        execution_row.addWidget(QLabel("Estado geral:"))
        execution_row.addWidget(self.run_state_label)
        return execution_row

    def _build_tests_panel(self) -> QGroupBox:
        group = QGroupBox("Testes configurados")
        layout = QVBoxLayout(group)
        self.test_list = TestListWidget()
        layout.addWidget(self.test_list)

        buttons = QHBoxLayout()
        self.new_button = QPushButton("Novo")
        self.edit_button = QPushButton("Editar")
        self.duplicate_button = QPushButton("Duplicar")
        self.delete_button = QPushButton("Excluir")
        buttons.addWidget(self.new_button)
        buttons.addWidget(self.edit_button)
        buttons.addWidget(self.duplicate_button)
        buttons.addWidget(self.delete_button)
        layout.addLayout(buttons)
        return group

    def _build_editor_panel(self) -> QGroupBox:
        group = QGroupBox("Configuração do teste selecionado")
        layout = QVBoxLayout(group)
        self.config_tabs = QTabWidget()
        self.config_tabs.addTab(self._build_request_tab(), "Requisição")
        self.config_tabs.addTab(self._build_test_tab(), "Execução")
        self.config_tabs.addTab(self._build_cases_tab(), "Casos")
        layout.addWidget(self.config_tabs)

        editor_actions = QHBoxLayout()
        editor_actions.addStretch()
        self.save_button = QPushButton("Salvar teste")
        self.save_button.setObjectName("primaryAction")
        self.cancel_edit_button = QPushButton("Cancelar edição")
        editor_actions.addWidget(self.save_button)
        editor_actions.addWidget(self.cancel_edit_button)
        layout.addLayout(editor_actions)
        return group

    def _build_request_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        form = QFormLayout()
        self.name_edit = QLineEdit()
        form.addRow("Nome do teste:", self.name_edit)

        request_line = QHBoxLayout()
        self.method_combo = QComboBox()
        self.method_combo.addItems([method.value for method in HttpMethod])
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("http://localhost:8080/rota")
        request_line.addWidget(self.method_combo)
        request_line.addWidget(self.url_edit, stretch=1)
        form.addRow("Método e URL:", request_line)

        self.authorization_edit = QLineEdit()
        self.authorization_edit.setPlaceholderText("Ex.: Bearer eyJ...")
        form.addRow("Authorization:", self.authorization_edit)
        self.content_type_combo = QComboBox()
        self.content_type_combo.setEditable(True)
        self.content_type_combo.addItems(
            ("application/json", "text/plain", "application/xml", "application/x-www-form-urlencoded")
        )
        form.addRow("Content-Type:", self.content_type_combo)
        self.timeout_spin = QDoubleSpinBox()
        self.timeout_spin.setRange(0.1, 3600.0)
        self.timeout_spin.setDecimals(1)
        self.timeout_spin.setValue(10.0)
        self.timeout_spin.setSuffix(" s")
        form.addRow("Timeout individual:", self.timeout_spin)
        layout.addLayout(form)

        layout.addWidget(QLabel("Headers (objeto JSON):"))
        self.headers_edit = QPlainTextEdit("{}")
        self.headers_edit.setPlaceholderText('{"X-Correlation-ID": "teste-1"}')
        layout.addWidget(self.headers_edit)
        body_header = QHBoxLayout()
        body_header.addWidget(QLabel("Body padrão:"))
        body_header.addStretch()
        self.format_json_button = QPushButton("Formatar JSON")
        body_header.addWidget(self.format_json_button)
        layout.addLayout(body_header)
        self.body_edit = QPlainTextEdit()
        self.body_edit.setPlaceholderText('{"chave": "valor"}')
        layout.addWidget(self.body_edit)
        return tab

    def _build_test_tab(self) -> QWidget:
        tab = QWidget()
        layout = QFormLayout(tab)
        self.total_spin = QSpinBox()
        self.total_spin.setRange(0, 1_000_000)
        self.total_spin.setReadOnly(True)
        self.total_spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        layout.addRow("Requisições por repetição (casos):", self.total_spin)
        self.concurrency_spin = QSpinBox()
        self.concurrency_spin.setRange(1, self.total_spin.value())
        self.concurrency_spin.setValue(5)
        layout.addRow("Concorrência máxima:", self.concurrency_spin)
        self.repetitions_spin = QSpinBox()
        self.repetitions_spin.setRange(1, 100_000)
        self.repetitions_spin.setValue(1)
        layout.addRow("Repetições:", self.repetitions_spin)
        self.continuous_repetition_check = QCheckBox(
            "Repetir continuamente até interromper"
        )
        self.continuous_repetition_check.setToolTip(
            "Executa todos os casos em ciclos até o botão Parar execução ser acionado."
        )
        layout.addRow("", self.continuous_repetition_check)
        self.repetition_interval_spin = QDoubleSpinBox()
        self.repetition_interval_spin.setRange(0.1, 86_400.0)
        self.repetition_interval_spin.setDecimals(1)
        self.repetition_interval_spin.setSingleStep(0.5)
        self.repetition_interval_spin.setValue(2.0)
        self.repetition_interval_spin.setSuffix(" s")
        self.repetition_interval_spin.setEnabled(False)
        self.repetition_interval_label = QLabel("Intervalo entre repetições:")
        self.repetition_interval_label.setEnabled(False)
        layout.addRow(
            self.repetition_interval_label,
            self.repetition_interval_spin,
        )
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(0, 3_600_000)
        self.interval_spin.setSuffix(" ms")
        layout.addRow("Intervalo entre disparos/ondas:", self.interval_spin)
        self.simultaneous_check = QCheckBox(
            "Disparar requisições internas simultaneamente"
        )
        self.simultaneous_check.setToolTip(
            "Cria ondas internas limitadas pela concorrência deste teste."
        )
        layout.addRow("", self.simultaneous_check)
        explanation = QLabel(
            "Esta opção sincroniza as requisições do teste. A opção global, "
            "fora do editor, sincroniza testes diferentes."
        )
        explanation.setWordWrap(True)
        layout.addRow("", explanation)
        return tab

    def _build_cases_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        explanation = QLabel(
            "Cada caso gera exatamente uma requisição por repetição. URL, headers "
            "e body do caso podem sobrescrever os valores padrão do teste."
        )
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        self.cases_tree = QTreeWidget()
        self.cases_tree.setColumnCount(3)
        self.cases_tree.setHeaderLabels(("Caso", "URL", "Body"))
        self.cases_tree.setRootIsDecorated(False)
        self.cases_tree.setAlternatingRowColors(True)
        cases_header = self.cases_tree.header()
        cases_header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cases_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.cases_tree)
        buttons = QHBoxLayout()
        self.add_case_button = QPushButton("Adicionar caso")
        self.edit_case_button = QPushButton("Editar caso")
        self.duplicate_case_button = QPushButton("Duplicar caso")
        self.delete_case_button = QPushButton("Excluir caso")
        buttons.addWidget(self.add_case_button)
        buttons.addWidget(self.edit_case_button)
        buttons.addWidget(self.duplicate_case_button)
        buttons.addWidget(self.delete_case_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        return tab

    def _build_summary_group(self) -> QWidget:
        panel = QWidget()
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(0, 0, 0, 0)
        self.summary_toggle = QToolButton()
        self.summary_toggle.setText("Resumo")
        self.summary_toggle.setCheckable(True)
        self.summary_toggle.setChecked(False)
        self.summary_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.summary_toggle.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.summary_toggle.setToolTip("Expandir ou recolher o resumo")
        outer.addWidget(self.summary_toggle)

        self.summary_content = QGroupBox()
        content_layout = QVBoxLayout(self.summary_content)
        selector_row = QHBoxLayout()
        selector_row.addWidget(QLabel("Visualizar:"))
        self.summary_selector = QComboBox()
        selector_row.addWidget(self.summary_selector)
        selector_row.addStretch()
        content_layout.addLayout(selector_row)

        grid = QGridLayout()
        self.summary_labels: dict[str, QLabel] = {}
        metrics = (
            ("planned", "Planejadas"), ("completed", "Concluídas"),
            ("successful", "Sucesso"), ("failed", "Erros"),
            ("cancelled", "Canceladas"), ("rps", "Req/s"),
            ("minimum", "Mínimo"), ("average", "Média"),
            ("median", "Mediana"), ("maximum", "Máximo"),
            ("p90", "P90"), ("p95", "P95"), ("p99", "P99"),
        )
        for index, (key, title) in enumerate(metrics):
            row = (index // 7) * 2
            column = index % 7
            grid.addWidget(QLabel(title), row, column)
            value = QLabel("0")
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(value, row + 1, column)
            self.summary_labels[key] = value
        grid.addWidget(QLabel("Códigos HTTP:"), 4, 0)
        self.status_distribution_label = QLabel("-")
        self.status_distribution_label.setWordWrap(True)
        grid.addWidget(self.status_distribution_label, 4, 1, 1, 6)
        content_layout.addLayout(grid)
        self.summary_content.setVisible(False)
        self.summary_toggle.toggled.connect(self._toggle_summary)
        outer.addWidget(self.summary_content)
        return panel

    @Slot(bool)
    def _toggle_summary(self, expanded: bool) -> None:
        self.summary_content.setVisible(expanded)
        self.summary_toggle.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
        )

    def _build_results_panel(self) -> QSplitter:
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.results_table = QTableView()
        self.results_table.setModel(self._results_model)
        self.results_table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.results_table.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.results_table.setAlternatingRowColors(True)
        header = self.results_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)
        splitter.addWidget(self.results_table)
        self.details_tabs = QTabWidget()
        self.general_details = self._read_only_text()
        self.response_details = self._read_only_text()
        self.exception_details = self._read_only_text()
        self.details_tabs.addTab(self.general_details, "Detalhes")
        self.details_tabs.addTab(self.response_details, "Corpo da resposta")
        self.details_tabs.addTab(self.exception_details, "Exceção")
        splitter.addWidget(self.details_tabs)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        return splitter

    @staticmethod
    def _read_only_text() -> QPlainTextEdit:
        editor = QPlainTextEdit()
        editor.setReadOnly(True)
        return editor

    def _connect_signals(self) -> None:
        self.import_tests_button.clicked.connect(self._import_tests)
        self.export_tests_button.clicked.connect(self._export_tests)
        self.new_button.clicked.connect(self._new_definition)
        self.edit_button.clicked.connect(self._edit_definition)
        self.duplicate_button.clicked.connect(self._duplicate_definition)
        self.delete_button.clicked.connect(self._delete_definition)
        self.save_button.clicked.connect(self._save_definition)
        self.cancel_edit_button.clicked.connect(self._cancel_editing)
        self.add_case_button.clicked.connect(self._add_case)
        self.edit_case_button.clicked.connect(self._edit_case)
        self.duplicate_case_button.clicked.connect(self._duplicate_case)
        self.delete_case_button.clicked.connect(self._delete_case)
        self.cases_tree.itemDoubleClicked.connect(
            lambda _item, _column: self._edit_case()
        )
        self.cases_tree.currentItemChanged.connect(
            lambda _current, _previous: self._refresh_controls()
        )
        self.test_list.currentItemChanged.connect(self._definition_selected)
        self.start_button.clicked.connect(self._start_tests)
        self.stop_button.clicked.connect(self._execution_controller.cancel)
        self.clear_button.clicked.connect(self._clear_results)
        self.format_json_button.clicked.connect(self._format_json_body)
        self.preferences_widget.theme_changed.connect(self._change_theme)
        self.total_spin.valueChanged.connect(self._sync_concurrency_limit)
        self.continuous_repetition_check.toggled.connect(
            self._continuous_repetition_toggled
        )
        self.summary_selector.currentIndexChanged.connect(self._update_live_summary)
        self._execution_controller.result_received.connect(self._receive_result)
        self._execution_controller.test_state_changed.connect(
            self._test_state_changed
        )
        self._execution_controller.state_changed.connect(self._set_run_state)
        self._execution_controller.run_finished.connect(self._run_finished)
        self._execution_controller.run_failed.connect(self._run_failed)
        self.results_table.selectionModel().currentRowChanged.connect(
            self._show_selected_result
        )

    @Slot(object)
    def _change_theme(self, theme: AppTheme) -> None:
        self._theme_manager.apply(theme)
        self.statusBar().showMessage(f"Tema alterado para {theme.display_name}", 3000)

    @Slot(bool)
    def _continuous_repetition_toggled(self, enabled: bool) -> None:
        self.repetitions_spin.setEnabled(not enabled)
        self.repetition_interval_spin.setEnabled(enabled)
        self.repetition_interval_label.setEnabled(enabled)

    @Slot()
    def _add_case(self) -> None:
        dialog = CaseDialog(self)
        if not dialog.exec() or dialog.request_case is None:
            return
        self._form_cases.append(dialog.request_case)
        self._refresh_cases_tree(selected_id=dialog.request_case.id)

    @Slot()
    def _edit_case(self) -> None:
        selected = self._selected_form_case()
        if selected is None or not self._editing:
            return
        dialog = CaseDialog(self, selected)
        if not dialog.exec() or dialog.request_case is None:
            return
        self._form_cases = [
            dialog.request_case if item.id == selected.id else item
            for item in self._form_cases
        ]
        self._refresh_cases_tree(selected_id=selected.id)

    @Slot()
    def _duplicate_case(self) -> None:
        selected = self._selected_form_case()
        if selected is None or not self._editing:
            return
        duplicate = selected.duplicate()
        self._form_cases.append(duplicate)
        self._refresh_cases_tree(selected_id=duplicate.id)

    @Slot()
    def _delete_case(self) -> None:
        selected = self._selected_form_case()
        if selected is None or not self._editing:
            return
        self._form_cases = [item for item in self._form_cases if item.id != selected.id]
        self._refresh_cases_tree()

    def _selected_form_case(self) -> RequestCase | None:
        item = self.cases_tree.currentItem()
        if item is None:
            return None
        case_id = str(item.data(0, Qt.ItemDataRole.UserRole))
        return next((case for case in self._form_cases if case.id == case_id), None)

    def _refresh_cases_tree(self, selected_id: str | None = None) -> None:
        previous_maximum = self.concurrency_spin.maximum()
        previous_concurrency = self.concurrency_spin.value()
        self.cases_tree.clear()
        for request_case in self._form_cases:
            body = "[Body padrão]" if request_case.body is None else request_case.body
            body_preview = " ".join(body.split())
            if len(body_preview) > 100:
                body_preview = body_preview[:97] + "..."
            item = QTreeWidgetItem(
                (
                    request_case.name,
                    request_case.url or "[URL padrão]",
                    body_preview,
                )
            )
            item.setData(0, Qt.ItemDataRole.UserRole, request_case.id)
            self.cases_tree.addTopLevelItem(item)
            if request_case.id == selected_id:
                self.cases_tree.setCurrentItem(item)
        self.total_spin.setValue(len(self._form_cases))
        new_maximum = max(1, len(self._form_cases))
        self.concurrency_spin.setMaximum(new_maximum)
        if previous_concurrency == previous_maximum:
            self.concurrency_spin.setValue(new_maximum)
        self._refresh_controls()

    def _load_definitions(self) -> None:
        try:
            self._mw_controller.load_definitions()
        except TestRepositoryError as exc:
            QMessageBox.critical(self, "Falha ao carregar testes", str(exc))
        self._refresh_definition_views()

    @Slot()
    def _import_tests(self) -> None:
        if self._execution_controller.state is not RunState.IDLE or self._editing:
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Importar testes de requisições", "", "Arquivos JSON (*.json)"
        )
        if not path:
            return
        try:
            context = self._mw_controller.import_test_file(path)
        except (TestRepositoryError, ValueError) as exc:
            QMessageBox.critical(self, "Falha ao importar testes", str(exc))
            return
        imported_ids = {definition.id for definition in context.definitions}
        self.global_sync_check.setChecked(context.synchronize_start)
        self._refresh_definition_views(
            selected_id=context.definitions[0].id,
            checked_ids=self.test_list.checked_ids() | imported_ids,
        )
        self.statusBar().showMessage(f"Testes importados: {len(context.definitions)}")

    @Slot()
    def _export_tests(self) -> None:
        if self._execution_controller.state is not RunState.IDLE or self._editing:
            return
        if not self._mw_controller.definitions:
            return
        dialog = QFileDialog(self, "Exportar todos os testes de requisições")
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setNameFilter("Arquivos JSON (*.json)")
        dialog.setDefaultSuffix("json")
        dialog.selectFile("testes-requisicoes.json")
        if not dialog.exec():
            return
        path = dialog.selectedFiles()[0]
        try:
            self._mw_controller.export_test_file(
                path, synchronize_start=self.global_sync_check.isChecked()
            )
        except (TestRepositoryError, ValueError) as exc:
            QMessageBox.critical(self, "Falha ao exportar testes", str(exc))
            return
        self.statusBar().showMessage(f"Arquivo de testes exportado: {path}")

    def _refresh_definition_views(
        self,
        *,
        selected_id: str | None = None,
        checked_ids: set[str] | None = None,
    ) -> None:
        if checked_ids is None:
            checked_ids = self.test_list.checked_ids()
        if selected_id is None:
            selected_id = self.test_list.selected_id()
        definitions = self._mw_controller.definitions
        self.test_list.set_definitions(
            definitions, checked_ids=checked_ids, selected_id=selected_id
        )
        if definitions and self.test_list.currentItem() is None:
            self.test_list.select_id(definitions[0].id)

        current_summary_id = self.summary_selector.currentData()
        self.summary_selector.blockSignals(True)
        self.summary_selector.clear()
        self.summary_selector.addItem("Resumo global", "")
        for definition in definitions:
            self.summary_selector.addItem(definition.name, definition.id)
        summary_index = self.summary_selector.findData(current_summary_id)
        self.summary_selector.setCurrentIndex(max(0, summary_index))
        self.summary_selector.blockSignals(False)
        self._update_live_summary()
        self._refresh_controls()

    @Slot()
    def _new_definition(self) -> None:
        self._editing = True
        self._editing_id = None
        self._clear_form()
        self.name_edit.setText("Novo teste")
        self.url_edit.setText("http://localhost:8080/")
        self._refresh_controls()
        self.name_edit.setFocus()
        self.name_edit.selectAll()

    @Slot()
    def _edit_definition(self) -> None:
        definition = self._selected_definition()
        if definition is None:
            return
        self._editing = True
        self._editing_id = definition.id
        self._fill_form(definition)
        self._refresh_controls()

    @Slot()
    def _duplicate_definition(self) -> None:
        definition = self._selected_definition()
        if definition is None:
            return
        try:
            duplicate = self._mw_controller.duplicate_definition(definition.id)
        except (TestRepositoryError, ValueError) as exc:
            QMessageBox.critical(self, "Falha ao duplicar teste", str(exc))
            return
        checked = self.test_list.checked_ids()
        self._refresh_definition_views(selected_id=duplicate.id, checked_ids=checked)
        self.statusBar().showMessage(f"Teste duplicado: {duplicate.name}")

    @Slot()
    def _delete_definition(self) -> None:
        definition = self._selected_definition()
        if definition is None:
            return
        answer = QMessageBox.question(
            self, "Excluir teste", f"Excluir permanentemente o teste “{definition.name}”?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self._mw_controller.delete_definition(definition.id)
        except (TestRepositoryError, ValueError) as exc:
            QMessageBox.critical(self, "Falha ao excluir teste", str(exc))
            return
        self._refresh_definition_views(
            checked_ids=self.test_list.checked_ids() - {definition.id}
        )
        self.statusBar().showMessage(f"Teste excluído: {definition.name}")

    @Slot()
    def _save_definition(self) -> None:
        if not self._form_cases:
            QMessageBox.warning(
                self,
                "Nenhum caso configurado",
                "Adicione pelo menos um caso. Cada caso gera uma requisição.",
            )
            return
        try:
            request = self._build_request_config()
            execution = self._build_test_config()
        except (ValueError, json.JSONDecodeError) as exc:
            QMessageBox.warning(self, "Configuração inválida", str(exc))
            return
        try:
            definition = self._mw_controller.save_definition(
                definition_id=self._editing_id,
                request=request,
                execution=execution,
                cases=self._form_cases,
            )
        except (TestRepositoryError, ValueError) as exc:
            QMessageBox.critical(self, "Falha ao salvar teste", str(exc))
            return
        checked = self.test_list.checked_ids()
        checked.add(definition.id)
        self._editing = False
        self._editing_id = None
        self._refresh_definition_views(
            selected_id=definition.id, checked_ids=checked
        )
        self.statusBar().showMessage(f"Teste salvo: {definition.name}")

    @Slot()
    def _cancel_editing(self) -> None:
        self._editing = False
        self._editing_id = None
        definition = self._selected_definition()
        if definition is not None:
            self._fill_form(definition)
        else:
            self._clear_form()
        self._refresh_controls()

    @Slot(object, object)
    def _definition_selected(self, _current: object, _previous: object) -> None:
        if self._editing:
            return
        definition = self._selected_definition()
        if definition is not None:
            self._fill_form(definition)
        self._refresh_controls()

    def _selected_definition(self) -> TestDefinition | None:
        selected_id = self.test_list.selected_id()
        return (
            self._mw_controller.definition_by_id(selected_id)
            if selected_id
            else None
        )

    def _fill_form(self, definition: TestDefinition) -> None:
        request = definition.request
        execution = definition.execution
        self.name_edit.setText(request.name)
        self.method_combo.setCurrentText(request.method.value)
        self.url_edit.setText(request.url)
        self.authorization_edit.setText(request.authorization)
        self.content_type_combo.setCurrentText(request.content_type)
        self.timeout_spin.setValue(request.timeout_seconds)
        self.headers_edit.setPlainText(json.dumps(request.headers, ensure_ascii=False, indent=2))
        self.body_edit.setPlainText(request.body)
        self.total_spin.setValue(execution.total_requests)
        self.concurrency_spin.setValue(execution.max_concurrency)
        self.repetitions_spin.setValue(execution.repetitions)
        self.repetition_interval_spin.setValue(
            max(0.1, execution.repetition_interval_ms / 1000)
        )
        self.continuous_repetition_check.setChecked(
            execution.repeat_until_stopped
        )
        self.interval_spin.setValue(execution.interval_ms)
        self.simultaneous_check.setChecked(execution.simultaneous_start)
        self._form_cases = list(definition.cases)
        self._refresh_cases_tree()

    def _clear_form(self) -> None:
        self.name_edit.clear()
        self.method_combo.setCurrentText(HttpMethod.GET.value)
        self.url_edit.clear()
        self.authorization_edit.clear()
        self.content_type_combo.setCurrentText("application/json")
        self.timeout_spin.setValue(10.0)
        self.headers_edit.setPlainText("{}")
        self.body_edit.clear()
        self._form_cases = [RequestCase.create(name="Caso 1", body="")]
        self._refresh_cases_tree()
        self.concurrency_spin.setValue(5)
        self.repetitions_spin.setValue(1)
        self.repetition_interval_spin.setValue(2.0)
        self.continuous_repetition_check.setChecked(False)
        self.interval_spin.setValue(0)
        self.simultaneous_check.setChecked(False)

    def _build_request_config(self) -> RequestConfig:
        raw_headers = json.loads(self.headers_edit.toPlainText().strip() or "{}")
        if not isinstance(raw_headers, dict):
            raise ValueError("Headers deve ser um objeto JSON.")
        headers: dict[str, str] = {}
        for name, value in raw_headers.items():
            if not isinstance(name, str):
                raise ValueError("Todo nome de header deve ser texto.")
            if isinstance(value, (dict, list)) or value is None:
                raise ValueError(f"O valor do header {name!r} deve ser escalar.")
            headers[name] = str(value)
        return RequestConfig(
            name=self.name_edit.text().strip(),
            method=HttpMethod(self.method_combo.currentText()),
            url=self.url_edit.text().strip(),
            headers=headers,
            authorization=self.authorization_edit.text(),
            content_type=self.content_type_combo.currentText(),
            body=self.body_edit.toPlainText(),
            timeout_seconds=self.timeout_spin.value(),
        )

    def _build_test_config(self) -> TestConfig:
        return TestConfig(
            total_requests=len(self._form_cases),
            max_concurrency=self.concurrency_spin.value(),
            repetitions=self.repetitions_spin.value(),
            interval_ms=self.interval_spin.value(),
            simultaneous_start=self.simultaneous_check.isChecked(),
            repeat_until_stopped=self.continuous_repetition_check.isChecked(),
            repetition_interval_ms=round(
                self.repetition_interval_spin.value() * 1000
            ),
        )

    @Slot()
    def _start_tests(self) -> None:
        checked_ids = self.test_list.checked_ids()
        selected = self._mw_controller.selected_definitions(checked_ids)
        if not selected:
            QMessageBox.warning(
                self, "Nenhum teste selecionado",
                "Marque pelo menos um teste na coluna Executar.",
            )
            return
        self._clear_results()
        self._mw_controller.begin_execution(selected)
        self._update_live_summary()
        try:
            self._execution_controller.start(
                selected, synchronize_start=self.global_sync_check.isChecked()
            )
        except (RuntimeError, ValueError) as exc:
            QMessageBox.warning(self, "Não foi possível iniciar", str(exc))

    @Slot(object)
    def _receive_result(self, result: RequestResult) -> None:
        self._results_model.append_result(result)
        self._update_live_summary()
        if self._results_model.rowCount() == 1:
            self.results_table.selectRow(0)

    @Slot(str, object, str)
    def _test_state_changed(
        self, test_id: str, state: TestExecutionState, message: str
    ) -> None:
        self.test_list.set_test_state(test_id, state, message)
        if state is TestExecutionState.ERROR:
            definition = self._mw_controller.definition_by_id(test_id)
            name = definition.name if definition is not None else test_id
            self.statusBar().showMessage(f"Erro em {name}: {message}")

    @Slot(object)
    def _set_run_state(self, state: RunState) -> None:
        self.run_state_label.setText(state.value)
        if state is RunState.RUNNING:
            self.statusBar().showMessage("Testes em andamento...")
        elif state is RunState.CANCELLING:
            self.statusBar().showMessage("Cancelando testes...")
        self._refresh_controls()

    def _refresh_controls(self) -> None:
        is_idle = self._execution_controller.state is RunState.IDLE
        has_selected_test = self.test_list.selected_id() is not None
        can_browse_tests = is_idle and not self._editing
        self.import_tests_button.setEnabled(can_browse_tests)
        self.export_tests_button.setEnabled(
            can_browse_tests and bool(self._mw_controller.definitions)
        )
        self.test_list.setEnabled(can_browse_tests)
        self.new_button.setEnabled(can_browse_tests)
        self.edit_button.setEnabled(can_browse_tests and has_selected_test)
        self.duplicate_button.setEnabled(can_browse_tests and has_selected_test)
        self.delete_button.setEnabled(can_browse_tests and has_selected_test)

        can_edit_test = is_idle and self._editing
        self.config_tabs.setEnabled(can_edit_test)
        self.save_button.setEnabled(can_edit_test)
        self.cancel_edit_button.setEnabled(can_edit_test)
        has_selected_case = self.cases_tree.currentItem() is not None
        self.add_case_button.setEnabled(can_edit_test)
        self.edit_case_button.setEnabled(can_edit_test and has_selected_case)
        self.duplicate_case_button.setEnabled(can_edit_test and has_selected_case)
        self.delete_case_button.setEnabled(can_edit_test and has_selected_case)

        self.global_sync_check.setEnabled(can_browse_tests)
        self.start_button.setEnabled(
            can_browse_tests and bool(self._mw_controller.definitions)
        )
        self.stop_button.setEnabled(
            self._execution_controller.state is RunState.RUNNING
        )
        self.clear_button.setEnabled(can_browse_tests)

    @Slot(bool)
    def _run_finished(self, cancelled: bool) -> None:
        self._update_live_summary()
        self.statusBar().showMessage(
            "Execução cancelada" if cancelled else "Execução concluída"
        )
        if self._close_pending:
            QTimer.singleShot(0, self.close)

    @Slot(str)
    def _run_failed(self, message: str) -> None:
        QMessageBox.critical(self, "Falha na execução", message)

    @Slot()
    def _clear_results(self) -> None:
        if self._execution_controller.state is not RunState.IDLE or self._editing:
            return
        self._results_model.clear()
        self.general_details.clear()
        self.response_details.clear()
        self.exception_details.clear()
        self._mw_controller.clear_execution()
        self.test_list.reset_states()
        self._update_live_summary()

    @Slot()
    def _format_json_body(self) -> None:
        body = self.body_edit.toPlainText().strip()
        if not body:
            return
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError as exc:
            QMessageBox.warning(
                self, "JSON inválido",
                f"Linha {exc.lineno}, coluna {exc.colno}: {exc.msg}",
            )
            return
        self.body_edit.setPlainText(json.dumps(parsed, ensure_ascii=False, indent=2))

    @Slot(int)
    def _sync_concurrency_limit(self, total: int) -> None:
        self.concurrency_spin.setMaximum(total)

    @Slot(QModelIndex, QModelIndex)
    def _show_selected_result(
        self, current: QModelIndex, _previous: QModelIndex
    ) -> None:
        result = self._results_model.result_at(current.row())
        if result is None:
            return
        definition = self._mw_controller.definition_by_id(result.test_id)
        request_headers = (
            definition.request.effective_headers() if definition is not None else {}
        )
        details = [
            f"Teste: {result.test_name}", f"ID: {result.test_id}",
            f"Caso: {result.case_name}", f"ID do caso: {result.case_id}",
            f"Sequência: {result.sequence}", f"Repetição: {result.repetition}",
            f"Início: {result.started_at.isoformat(timespec='milliseconds')}",
            f"Término: {result.finished_at.isoformat(timespec='milliseconds')}",
            f"Tempo: {result.elapsed_ms:.3f} ms", f"Método: {result.method.value}",
            f"URL: {result.url}",
            f"Status HTTP: {result.status_label}",
            f"Tamanho: {result.response_size_bytes} bytes", f"Estado: {result.state_label}",
            "", "Headers da requisição:",
            json.dumps(request_headers, ensure_ascii=False, indent=2),
            "", "Headers da resposta:",
            json.dumps(result.response_headers, ensure_ascii=False, indent=2),
        ]
        self.general_details.setPlainText("\n".join(details))
        body = result.response_body
        if result.response_body_truncated:
            body += "\n\n[Prévia truncada em 64 KiB]"
        self.response_details.setPlainText(body or "[Resposta sem corpo]")
        exception = f"{result.exception_type}\n{result.exception_message}".strip()
        self.exception_details.setPlainText(exception or "[Nenhuma exceção]")
        if result.exception_type:
            self.details_tabs.setCurrentWidget(self.exception_details)
        elif not result.success and result.response_body:
            self.details_tabs.setCurrentWidget(self.response_details)
        else:
            self.details_tabs.setCurrentWidget(self.general_details)

    @Slot()
    def _update_live_summary(self) -> None:
        test_id = str(self.summary_selector.currentData() or "")
        self._update_summary(
            self._mw_controller.calculate_summary(
                self._results_model.results,
                test_id=test_id,
            )
        )

    def _update_summary(self, summary: TestSummary) -> None:
        values = {
            "planned": (
                "Contínuo" if summary.planned is None else str(summary.planned)
            ),
            "completed": str(summary.completed),
            "successful": str(summary.successful), "failed": str(summary.failed),
            "cancelled": str(summary.cancelled),
            "rps": f"{summary.requests_per_second:.2f}",
            "minimum": f"{summary.minimum_ms:.2f} ms",
            "average": f"{summary.average_ms:.2f} ms",
            "median": f"{summary.median_ms:.2f} ms",
            "maximum": f"{summary.maximum_ms:.2f} ms",
            "p90": f"{summary.p90_ms:.2f} ms",
            "p95": f"{summary.p95_ms:.2f} ms",
            "p99": f"{summary.p99_ms:.2f} ms",
        }
        for key, value in values.items():
            self.summary_labels[key].setText(value)
        distribution = "  ".join(
            f"{status}: {count}" for status, count in summary.status_distribution.items()
        )
        self.status_distribution_label.setText(distribution or "-")

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._execution_controller.state is RunState.IDLE:
            event.accept()
            return
        if self._close_pending:
            event.ignore()
            return
        answer = QMessageBox.question(
            self, "Testes em andamento", "Cancelar todos os testes e fechar a aplicação?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._close_pending = True
            self._execution_controller.cancel()
        event.ignore()
