#!/usr/bin/env python3
"""macfm — lightweight macOS file manager."""
import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPalette, QColor

from ui.main_window import MainWindow
from ui.themes import THEMES, build_qss

DEFAULT_THEME = "dark"


def apply_palette(app: QApplication, theme_key: str):
    """Set QPalette Highlight so icon-mode selection is visible (QSS alone doesn't reach the delegate)."""
    sel_color = THEMES[theme_key]["list_selected"]
    palette = app.palette()
    palette.setColor(QPalette.ColorRole.Highlight, QColor(sel_color))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    app.setPalette(palette)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("macfm")

    # Force Fusion style so QSS stylesheets fully apply on macOS
    # (native Aqua style ignores many QSS rules, especially background colors)
    app.setStyle("Fusion")

    app.setStyleSheet(build_qss(THEMES[DEFAULT_THEME]))
    apply_palette(app, DEFAULT_THEME)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
