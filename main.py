#!/usr/bin/env python3
"""macfm — lightweight macOS file manager."""
import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from ui.main_window import MainWindow
from ui.themes import THEMES, build_qss

DEFAULT_THEME = "dark"


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("macfm")

    # Force Fusion style so QSS stylesheets fully apply on macOS
    # (native Aqua style ignores many QSS rules, especially background colors)
    app.setStyle("Fusion")

    app.setStyleSheet(build_qss(THEMES[DEFAULT_THEME]))

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
