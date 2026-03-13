#!/usr/bin/env python3
"""macfm — lightweight macOS file manager."""
import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from ui.main_window import MainWindow
from ui.theme import STYLE


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("macfm")
    app.setStyleSheet(STYLE)

    # Use macOS native menubar
    app.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeMenuBar, False)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
