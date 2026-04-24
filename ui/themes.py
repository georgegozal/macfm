"""Theme definitions. Each theme is a dict of color variables → generates QSS."""

from typing import TypedDict


class Theme(TypedDict):
    name: str
    bg: str
    bg2: str
    surface: str
    sidebar_bg: str
    sidebar_text: str
    sidebar_section: str
    sidebar_hover: str
    sidebar_selected: str
    sidebar_selected_text: str
    sidebar_sep: str
    toolbar_bg: str
    toolbar_border: str
    text: str
    text_secondary: str
    accent: str
    border: str
    input_bg: str
    list_bg: str
    list_alt: str
    list_hover: str
    list_selected: str
    header_bg: str
    header_text: str
    scrollbar: str
    scrollbar_handle: str
    btn_bg: str
    btn_border: str
    menu_bg: str
    statusbar_bg: str


THEMES: dict[str, Theme] = {

    "dark": {
        "name": "Dark",
        "bg": "#1c1c1c",
        "bg2": "#111111",
        "surface": "#252525",
        "sidebar_bg": "#1a1a1a",
        "sidebar_text": "#cccccc",
        "sidebar_section": "#666666",
        "sidebar_hover": "#2e2e2e",
        "sidebar_selected": "#0a84ff",
        "sidebar_selected_text": "#ffffff",
        "sidebar_sep": "#333333",
        "toolbar_bg": "#2b2b2b",
        "toolbar_border": "#3a3a3a",
        "text": "#dddddd",
        "text_secondary": "#888888",
        "accent": "#0a84ff",
        "border": "#3a3a3a",
        "input_bg": "#1a1a1a",
        "list_bg": "#1c1c1c",
        "list_alt": "#202020",
        "list_hover": "#2a2a2a",
        "list_selected": "#1864ab",
        "header_bg": "#252525",
        "header_text": "#999999",
        "scrollbar": "#1c1c1c",
        "scrollbar_handle": "#444444",
        "btn_bg": "#3a3a3a",
        "btn_border": "#555555",
        "menu_bg": "#2b2b2b",
        "statusbar_bg": "#1e1e1e",
    },

    "dracula": {
        "name": "Dracula",
        "bg": "#282a36",
        "bg2": "#21222c",
        "surface": "#343746",
        "sidebar_bg": "#21222c",
        "sidebar_text": "#f8f8f2",
        "sidebar_section": "#6272a4",
        "sidebar_hover": "#343746",
        "sidebar_selected": "#bd93f9",
        "sidebar_selected_text": "#282a36",
        "sidebar_sep": "#44475a",
        "toolbar_bg": "#21222c",
        "toolbar_border": "#44475a",
        "text": "#f8f8f2",
        "text_secondary": "#6272a4",
        "accent": "#bd93f9",
        "border": "#44475a",
        "input_bg": "#21222c",
        "list_bg": "#282a36",
        "list_alt": "#2d2f3f",
        "list_hover": "#343746",
        "list_selected": "#bd93f9cc",
        "header_bg": "#21222c",
        "header_text": "#6272a4",
        "scrollbar": "#282a36",
        "scrollbar_handle": "#44475a",
        "btn_bg": "#343746",
        "btn_border": "#44475a",
        "menu_bg": "#21222c",
        "statusbar_bg": "#21222c",
    },

    "nord": {
        "name": "Nord",
        "bg": "#2e3440",
        "bg2": "#242933",
        "surface": "#3b4252",
        "sidebar_bg": "#242933",
        "sidebar_text": "#eceff4",
        "sidebar_section": "#4c566a",
        "sidebar_hover": "#3b4252",
        "sidebar_selected": "#5e81ac",
        "sidebar_selected_text": "#eceff4",
        "sidebar_sep": "#3b4252",
        "toolbar_bg": "#2e3440",
        "toolbar_border": "#3b4252",
        "text": "#eceff4",
        "text_secondary": "#4c566a",
        "accent": "#88c0d0",
        "border": "#3b4252",
        "input_bg": "#242933",
        "list_bg": "#2e3440",
        "list_alt": "#313748",
        "list_hover": "#3b4252",
        "list_selected": "#5e81accc",
        "header_bg": "#2e3440",
        "header_text": "#4c566a",
        "scrollbar": "#2e3440",
        "scrollbar_handle": "#4c566a",
        "btn_bg": "#3b4252",
        "btn_border": "#4c566a",
        "menu_bg": "#2e3440",
        "statusbar_bg": "#242933",
    },

    "gruvbox": {
        "name": "Gruvbox",
        "bg": "#282828",
        "bg2": "#1d2021",
        "surface": "#3c3836",
        "sidebar_bg": "#1d2021",
        "sidebar_text": "#ebdbb2",
        "sidebar_section": "#7c6f64",
        "sidebar_hover": "#3c3836",
        "sidebar_selected": "#d79921",
        "sidebar_selected_text": "#282828",
        "sidebar_sep": "#3c3836",
        "toolbar_bg": "#282828",
        "toolbar_border": "#3c3836",
        "text": "#ebdbb2",
        "text_secondary": "#7c6f64",
        "accent": "#d79921",
        "border": "#3c3836",
        "input_bg": "#1d2021",
        "list_bg": "#282828",
        "list_alt": "#2d2d2d",
        "list_hover": "#3c3836",
        "list_selected": "#d79921cc",
        "header_bg": "#1d2021",
        "header_text": "#7c6f64",
        "scrollbar": "#282828",
        "scrollbar_handle": "#504945",
        "btn_bg": "#3c3836",
        "btn_border": "#504945",
        "menu_bg": "#282828",
        "statusbar_bg": "#1d2021",
    },

    "light": {
        "name": "Light",
        "bg": "#f5f5f5",
        "bg2": "#ebebeb",
        "surface": "#ffffff",
        "sidebar_bg": "#e8e8e8",
        "sidebar_text": "#333333",
        "sidebar_section": "#888888",
        "sidebar_hover": "#dcdcdc",
        "sidebar_selected": "#007aff",
        "sidebar_selected_text": "#ffffff",
        "sidebar_sep": "#cccccc",
        "toolbar_bg": "#eeeeee",
        "toolbar_border": "#cccccc",
        "text": "#1a1a1a",
        "text_secondary": "#666666",
        "accent": "#007aff",
        "border": "#cccccc",
        "input_bg": "#ffffff",
        "list_bg": "#fafafa",
        "list_alt": "#f0f0f0",
        "list_hover": "#e8f0ff",
        "list_selected": "#007aff66",
        "header_bg": "#eeeeee",
        "header_text": "#666666",
        "scrollbar": "#f5f5f5",
        "scrollbar_handle": "#bbbbbb",
        "btn_bg": "#e5e5e5",
        "btn_border": "#cccccc",
        "menu_bg": "#f0f0f0",
        "statusbar_bg": "#e8e8e8",
    },
}


def build_qss(t: Theme) -> str:
    return f"""
* {{
    font-family: -apple-system, "SF Pro Text", "Helvetica Neue", Arial, sans-serif;
    font-size: 13px;
    color: {t['text']};
}}

QMainWindow, QWidget {{
    background: {t['bg']};
}}

/* ── sidebar ─────────────────────────────────────────────── */
#sidebar {{
    background: {t['sidebar_bg']};
    border-right: 1px solid {t['sidebar_sep']};
}}

QLabel#sidebarSection {{
    background: {t['sidebar_bg']};
    color: {t['sidebar_section']};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.8px;
    padding: 8px 0 2px 8px;
}}

QListWidget#sidebarList {{
    background: {t['sidebar_bg']};
    color: {t['sidebar_text']};
    border: none;
    outline: none;
    padding: 0 4px;
}}

QListWidget#sidebarList::item {{
    color: {t['sidebar_text']};
    padding: 5px 6px;
    border-radius: 5px;
    margin: 1px 0;
}}

QListWidget#sidebarList::item:hover {{
    background: {t['sidebar_hover']};
    color: {t['sidebar_text']};
}}

QListWidget#sidebarList::item:selected {{
    background: {t['sidebar_selected']};
    color: {t['sidebar_selected_text']};
}}

QFrame#sidebarSep {{
    background: {t['sidebar_sep']};
    border: none;
    max-height: 1px;
    margin: 4px 8px;
}}

/* ── toolbar ─────────────────────────────────────────────── */
QToolBar#mainToolbar {{
    background: {t['toolbar_bg']};
    border-bottom: 1px solid {t['toolbar_border']};
    padding: 0;
    spacing: 0;
}}

#toolbar {{
    background: {t['toolbar_bg']};
}}

QToolButton#navBtn {{
    background: transparent;
    border: none;
    color: {t['text']};
    font-size: 16px;
    padding: 4px 8px;
    border-radius: 4px;
    min-width: 28px;
}}

QToolButton#navBtn:hover  {{ background: {t['border']}; }}
QToolButton#navBtn:pressed {{ background: {t['btn_bg']}; }}
QToolButton#navBtn:disabled {{ color: {t['text_secondary']}; }}

QLineEdit#addressBar {{
    background: {t['input_bg']};
    border: 1px solid {t['border']};
    border-radius: 5px;
    color: {t['text']};
    padding: 3px 8px;
    selection-background-color: {t['accent']};
}}

QPushButton#viewToggle {{
    background: {t['btn_bg']};
    border: 1px solid {t['btn_border']};
    border-radius: 4px;
    color: {t['text']};
    font-size: 14px;
    min-width: 28px;
    min-height: 28px;
    max-width: 28px;
    max-height: 28px;
}}

QPushButton#viewToggle:hover   {{ background: {t['border']}; }}
QPushButton#viewToggle:checked {{
    background: {t['accent']};
    color: #ffffff;
    border-color: {t['accent']};
}}

/* ── file browser ────────────────────────────────────────── */
QListView, QTableView {{
    background: {t['list_bg']};
    color: {t['text']};
    selection-background-color: {t['list_selected']};
    selection-color: {t['text']};
    outline: none;
    border: none;
}}

QListView::item:hover, QTableView::item:hover {{
    background: {t['list_hover']};
}}

QListView::item:selected, QTableView::item:selected {{
    background: {t['list_selected']};
    color: {t['text']};
}}

QHeaderView::section {{
    background: {t['header_bg']};
    color: {t['header_text']};
    border: none;
    border-bottom: 1px solid {t['border']};
    border-right: 1px solid {t['border']};
    padding: 4px 8px;
    font-size: 11px;
    font-weight: 600;
}}

QTableView {{ alternate-background-color: {t['list_alt']}; }}

/* ── status bar ──────────────────────────────────────────── */
QStatusBar {{
    background: {t['statusbar_bg']};
    color: {t['text_secondary']};
    border-top: 1px solid {t['border']};
    font-size: 11px;
}}

/* ── splitter ────────────────────────────────────────────── */
QSplitter::handle {{
    background: {t['sidebar_sep']};
    width: 4px;
}}
QSplitter::handle:hover {{
    background: {t['accent']};
}}

/* ── scrollbar ───────────────────────────────────────────── */
QScrollBar:vertical {{
    background: {t['scrollbar']};
    width: 8px;
    margin: 0;
    border: none;
}}
QScrollBar::handle:vertical {{
    background: {t['scrollbar_handle']};
    border-radius: 4px;
    min-height: 20px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; border: none; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}

QScrollBar:horizontal {{
    background: {t['scrollbar']};
    height: 8px;
    border: none;
}}
QScrollBar::handle:horizontal {{
    background: {t['scrollbar_handle']};
    border-radius: 4px;
    min-width: 20px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; border: none; }}

/* ── dialogs ─────────────────────────────────────────────── */
QDialog, QInputDialog, QMessageBox {{
    background: {t['surface']};
    color: {t['text']};
}}

QInputDialog QLineEdit, QDialog QLineEdit {{
    background: {t['input_bg']};
    border: 1px solid {t['border']};
    color: {t['text']};
    border-radius: 4px;
    padding: 4px 8px;
}}

QLabel {{
    color: {t['text']};
    background: transparent;
}}

QPushButton {{
    background: {t['btn_bg']};
    border: 1px solid {t['btn_border']};
    border-radius: 4px;
    color: {t['text']};
    padding: 4px 16px;
    min-width: 60px;
}}
QPushButton:hover  {{ background: {t['border']}; }}
QPushButton:pressed {{ background: {t['btn_border']}; }}
QPushButton:default {{
    background: {t['accent']};
    border-color: {t['accent']};
    color: #ffffff;
}}

/* ── menubar ─────────────────────────────────────────────── */
QMenuBar {{
    background: {t['toolbar_bg']};
    color: {t['text']};
    border-bottom: 1px solid {t['toolbar_border']};
}}
QMenuBar::item {{ background: transparent; padding: 4px 10px; }}
QMenuBar::item:selected {{ background: {t['border']}; border-radius: 3px; }}

QMenu {{
    background: {t['menu_bg']};
    color: {t['text']};
    border: 1px solid {t['border']};
    padding: 4px 0;
}}
QMenu::item {{ padding: 5px 24px 5px 24px; }}
QMenu::item:selected {{ background: {t['accent']}; color: #ffffff; }}
QMenu::item:disabled {{ color: {t['text_secondary']}; }}
QMenu::separator {{ background: {t['border']}; height: 1px; margin: 3px 8px; }}
QMenu::indicator {{ width: 14px; height: 14px; }}

/* ── context menu ────────────────────────────────────────── */
QMenu#contextMenu {{
    background: {t['menu_bg']};
    border: 1px solid {t['border']};
    border-radius: 6px;
    padding: 4px 0;
}}

/* ── tabs ────────────────────────────────────────────────── */
QTabWidget::pane {{
    border: none;
    background: {t['list_bg']};
}}

QTabBar {{
    background: {t['toolbar_bg']};
}}

QTabBar::tab {{
    background: {t['toolbar_bg']};
    color: {t['text_secondary']};
    border: none;
    border-bottom: 2px solid transparent;
    padding: 6px 14px;
    min-width: 80px;
    max-width: 200px;
}}

QTabBar::tab:selected {{
    color: {t['text']};
    border-bottom: 2px solid {t['accent']};
    background: {t['bg']};
}}

QTabBar::tab:hover:!selected {{
    background: {t['list_hover']};
    color: {t['text']};
}}

QTabBar::close-button {{
    subcontrol-position: right;
}}

QToolButton#newTabBtn {{
    background: transparent;
    border: none;
    color: {t['text_secondary']};
    font-size: 18px;
    padding: 2px 8px;
    border-radius: 4px;
}}

QToolButton#newTabBtn:hover {{
    background: {t['list_hover']};
    color: {t['text']};
}}

/* ── conflict dialog ─────────────────────────────────────── */
QLabel#conflictInfoBox {{
    background: {t['surface']};
    border: 1px solid {t['border']};
    border-radius: 4px;
    padding: 8px;
    min-width: 180px;
}}

/* ── filter bar ──────────────────────────────────────────── */
QLineEdit#filterBar {{
    background: {t['input_bg']};
    border: none;
    border-bottom: 1px solid {t['accent']};
    color: {t['text']};
    padding: 4px 8px;
    font-size: 12px;
}}

/* ── terminal pane ───────────────────────────────────────── */
QWidget#termBar {{
    background: {t['bg2']};
    border-top: 1px solid {t['border']};
}}

QLabel#termLabel {{
    color: {t['text_secondary']};
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.5px;
}}

QPushButton#termCloseBtn {{
    color: {t['text_secondary']};
    background: transparent;
    border: none;
    font-size: 11px;
    padding: 0;
}}

QPushButton#termCloseBtn:hover {{
    color: {t['text']};
}}

QPlainTextEdit#termView {{
    background: {t['bg2']};
    color: {t['text']};
    border: none;
    selection-background-color: {t['accent']};
}}

/* ── rename dialog hint ──────────────────────────────────── */
QLabel#hintLabel {{
    color: {t['text_secondary']};
    font-size: 11px;
}}
"""
