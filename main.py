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
    app.setOrganizationDomain("com.macfm")

    # Force Fusion style so QSS stylesheets fully apply on macOS
    # (native Aqua style ignores many QSS rules, especially background colors)
    app.setStyle("Fusion")

    app.setStyleSheet(build_qss(THEMES[DEFAULT_THEME]))
    apply_palette(app, DEFAULT_THEME)

    # Accept a folder path from the command line or from macOS "Open With" /
    # default-app launch (Finder passes the path as the first argument or via
    # the NSOpenFiles / application:openFile: mechanism handled below).
    import os
    start_path: str | None = None
    for arg in sys.argv[1:]:
        if os.path.isdir(arg):
            start_path = arg
            break

    window = MainWindow(start_path=start_path)

    # macOS Open-With / default app: Finder sends openFile events after launch.
    # We intercept them by installing a QApplication file-open event handler.
    from PyQt6.QtCore import QEvent
    class _OpenHandler:
        def eventFilter(self_, obj, event):          # noqa: N805
            if event.type() == QEvent.Type.FileOpen:
                path = event.file()
                if os.path.isdir(path):
                    window.navigate_to(path)
            return False
    _handler = _OpenHandler()
    app.installEventFilter(_handler)  # type: ignore[arg-type]

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
