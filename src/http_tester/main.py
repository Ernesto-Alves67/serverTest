from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon

from http_tester.ui.main_window import MainWindow
from http_tester.ui.theme_manager import ThemeManager


def main() -> int:
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("HTTPTester.Desktop")
    app = QApplication(sys.argv)
    app.setOrganizationName("HTTP Tester")
    app.setOrganizationDomain("http-tester.local")
    app.setApplicationName("Testador de Concorrencia HTTP")
    app.setDesktopFileName("http-tester")
    app.setWindowIcon(QIcon(":/http-tester/icons/app.svg"))
    theme_manager = ThemeManager(app)
    theme_manager.apply_saved()
    window = MainWindow(theme_manager=theme_manager)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
