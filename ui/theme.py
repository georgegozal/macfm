"""Global stylesheet — follows macOS dark/light system setting."""

STYLE = """
QMainWindow, QWidget {
    font-family: -apple-system, "SF Pro Text", "Helvetica Neue", sans-serif;
    font-size: 13px;
}

/* ── sidebar ─────────────────────────────────────────────── */
#sidebar {
    background: #1e1e1e;
    border-right: 1px solid #333;
}

QLabel#sidebarSection {
    color: #888;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.8px;
    padding: 8px 0 2px 0;
    text-transform: uppercase;
}

QListWidget#sidebarList {
    background: transparent;
    color: #ccc;
    border: none;
    outline: none;
}

QListWidget#sidebarList::item {
    padding: 5px 4px;
    border-radius: 4px;
}

QListWidget#sidebarList::item:hover {
    background: #2a2a2a;
}

QListWidget#sidebarList::item:selected {
    background: #0a84ff;
    color: #fff;
}

QFrame#sidebarSep {
    color: #333;
    margin: 4px 8px;
}

/* ── toolbar ─────────────────────────────────────────────── */
QToolBar#mainToolbar {
    background: #2b2b2b;
    border-bottom: 1px solid #3a3a3a;
    spacing: 0;
    padding: 0;
}

#toolbar {
    background: transparent;
}

QToolButton#navBtn {
    background: transparent;
    border: none;
    color: #ccc;
    font-size: 16px;
    padding: 4px 8px;
    border-radius: 4px;
}

QToolButton#navBtn:hover  { background: #3a3a3a; }
QToolButton#navBtn:pressed { background: #444; }
QToolButton#navBtn:disabled { color: #555; }

QLineEdit#addressBar {
    background: #1a1a1a;
    border: 1px solid #444;
    border-radius: 5px;
    color: #ddd;
    padding: 3px 8px;
    selection-background-color: #0a84ff;
}

QPushButton#viewToggle {
    background: #3a3a3a;
    border: 1px solid #555;
    border-radius: 4px;
    color: #ccc;
    font-size: 14px;
}

QPushButton#viewToggle:hover   { background: #444; }
QPushButton#viewToggle:checked { background: #0a84ff; color: #fff; border-color: #0a84ff; }

/* ── file browser ────────────────────────────────────────── */
QListView, QTableView {
    background: #1c1c1c;
    color: #ddd;
    selection-background-color: #0a84ff30;
    selection-color: #fff;
    outline: none;
}

QListView::item:hover, QTableView::item:hover {
    background: #2a2a2a;
}

QListView::item:selected, QTableView::item:selected {
    background: #0a84ff55;
}

QHeaderView::section {
    background: #252525;
    color: #999;
    border: none;
    border-bottom: 1px solid #3a3a3a;
    padding: 4px 8px;
    font-size: 11px;
}

QTableView { alternate-background-color: #202020; }

/* ── status bar ──────────────────────────────────────────── */
QStatusBar {
    background: #1e1e1e;
    color: #888;
    border-top: 1px solid #333;
    font-size: 11px;
}

/* ── splitter ────────────────────────────────────────────── */
QSplitter::handle { background: #333; }

/* ── scrollbar ───────────────────────────────────────────── */
QScrollBar:vertical {
    background: #1c1c1c;
    width: 8px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #444;
    border-radius: 4px;
    min-height: 20px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

QScrollBar:horizontal {
    background: #1c1c1c;
    height: 8px;
}
QScrollBar::handle:horizontal {
    background: #444;
    border-radius: 4px;
    min-width: 20px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

/* ── dialogs ─────────────────────────────────────────────── */
QInputDialog, QMessageBox {
    background: #2b2b2b;
    color: #ddd;
}

QInputDialog QLineEdit {
    background: #1a1a1a;
    border: 1px solid #555;
    color: #ddd;
    border-radius: 4px;
    padding: 4px 8px;
}

QPushButton {
    background: #3a3a3a;
    border: 1px solid #555;
    border-radius: 4px;
    color: #ddd;
    padding: 4px 16px;
}
QPushButton:hover  { background: #444; }
QPushButton:pressed { background: #555; }

QMenuBar {
    background: #2b2b2b;
    color: #ccc;
}
QMenuBar::item:selected { background: #3a3a3a; }

QMenu {
    background: #2b2b2b;
    color: #ccc;
    border: 1px solid #444;
}
QMenu::item:selected { background: #0a84ff; color: #fff; }
QMenu::separator { background: #444; height: 1px; margin: 2px 8px; }
"""
