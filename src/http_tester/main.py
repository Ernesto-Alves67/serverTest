from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from http_tester.ui.main_window import MainWindow
from http_tester.ui.theme_manager import ThemeManager


def main() -> int:
    app = QApplication(sys.argv)
    app.setOrganizationName("HTTP Tester")
    app.setOrganizationDomain("http-tester.local")
    app.setApplicationName("Testador de Concorrencia HTTP")
    theme_manager = ThemeManager(app)
    theme_manager.apply_saved()
    window = MainWindow(theme_manager=theme_manager)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
