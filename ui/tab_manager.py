"""Tab manager — wraps QTabWidget, one FileBrowser per tab."""
from pathlib import Path

from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QTabWidget, QToolButton, QSizePolicy
)

from ui.browser import FileBrowser


class TabManager(QWidget):
    """
    Proxy widget over QTabWidget.
    Exposes the same public API as FileBrowser so MainWindow needs
    minimal changes — every call is forwarded to the active tab.

    Signals are re-emitted from the active browser so MainWindow
    always receives events from whichever tab is currently visible.
    """

    # mirrors FileBrowser signals
    navigated                = pyqtSignal(str)
    selection_changed        = pyqtSignal(list)
    status_message           = pyqtSignal(str)
    request_bulk_rename      = pyqtSignal(list)
    request_copy             = pyqtSignal()
    request_cut              = pyqtSignal()
    request_paste            = pyqtSignal()
    request_delete           = pyqtSignal()
    request_rename           = pyqtSignal()
    request_new_folder       = pyqtSignal()
    request_new_file         = pyqtSignal()
    request_open_terminal    = pyqtSignal()
    request_open_in_new_tab  = pyqtSignal(str)
    request_paste_into       = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tabs = QTabWidget()
        self._tabs.setTabsClosable(True)
        self._tabs.setMovable(True)
        self._tabs.setDocumentMode(True)       # cleaner look on macOS
        self._tabs.tabCloseRequested.connect(self._close_tab)
        self._tabs.currentChanged.connect(self._on_tab_switched)

        # "+" new-tab button in the corner
        self._btn_new = QToolButton()
        self._btn_new.setText("+")
        self._btn_new.setObjectName("newTabBtn")
        self._btn_new.setToolTip("New Tab  Ctrl+T")
        self._btn_new.clicked.connect(lambda: self.new_tab(self.current_path()))
        self._tabs.setCornerWidget(self._btn_new, Qt.Corner.TopRightCorner)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._tabs)

        # open the first tab at Home
        self.new_tab(str(Path.home()))
        self._update_tabbar_visibility()

    # ── tab lifecycle ────────────────────────────────────────────────────────

    def new_tab(self, path: str = None):
        """Open a new tab, optionally at a specific path."""
        if path is None:
            path = str(Path.home())
        browser = FileBrowser()
        browser.navigate(path)
        title = Path(path).name or path
        idx = self._tabs.addTab(browser, title)
        self._tabs.setCurrentIndex(idx)
        self._connect_browser(browser)
        self._update_tabbar_visibility()

    def _close_tab(self, idx: int):
        if self._tabs.count() <= 1:
            return          # never close the last tab
        self._tabs.removeTab(idx)
        self._update_tabbar_visibility()

    def _update_tabbar_visibility(self):
        """Show tab bar only when there are 2+ tabs."""
        self._tabs.tabBar().setVisible(self._tabs.count() > 1)

    def _on_tab_switched(self, idx: int):
        browser = self._tabs.widget(idx)
        if browser:
            # re-emit current browser's last known path
            self.navigated.emit(browser.current_path())

    # ── connect a new browser's signals to our proxy signals ─────────────────

    def _connect_browser(self, browser: FileBrowser):
        browser.navigated.connect(self._on_browser_navigated)
        browser.selection_changed.connect(self.selection_changed)
        browser.status_message.connect(self.status_message)
        browser.request_bulk_rename.connect(self.request_bulk_rename)
        browser.request_copy.connect(self.request_copy)
        browser.request_cut.connect(self.request_cut)
        browser.request_paste.connect(self.request_paste)
        browser.request_delete.connect(self.request_delete)
        browser.request_rename.connect(self.request_rename)
        browser.request_new_folder.connect(self.request_new_folder)
        browser.request_new_file.connect(self.request_new_file)
        browser.request_open_terminal.connect(self.request_open_terminal)
        browser.request_open_in_new_tab.connect(self.request_open_in_new_tab)
        browser.request_paste_into.connect(self.request_paste_into)

    def _on_browser_navigated(self, path: str):
        # update the tab title
        idx = self._tabs.indexOf(self.sender())
        if idx >= 0:
            title = Path(path).name or path
            self._tabs.setTabText(idx, title)
            self._tabs.setTabToolTip(idx, path)
        # only re-emit if this is the active tab
        if self.sender() is self._active_browser():
            self.navigated.emit(path)

    # ── proxy: FileBrowser public API ────────────────────────────────────────

    def _active_browser(self) -> FileBrowser | None:
        return self._tabs.currentWidget()

    def navigate(self, path: str):
        b = self._active_browser()
        if b:
            b.navigate(path)

    def go_back(self):
        b = self._active_browser()
        if b:
            b.go_back()

    def go_forward(self):
        b = self._active_browser()
        if b:
            b.go_forward()

    def go_up(self):
        b = self._active_browser()
        if b:
            b.go_up()

    def current_path(self) -> str:
        b = self._active_browser()
        return b.current_path() if b else str(Path.home())

    def can_go_back(self) -> bool:
        b = self._active_browser()
        return b.can_go_back() if b else False

    def can_go_forward(self) -> bool:
        b = self._active_browser()
        return b.can_go_forward() if b else False

    def set_icon_view(self):
        b = self._active_browser()
        if b:
            b.set_icon_view()

    def set_detail_view(self):
        b = self._active_browser()
        if b:
            b.set_detail_view()

    def selected_paths(self) -> list[str]:
        b = self._active_browser()
        return b.selected_paths() if b else []

    def refresh(self):
        b = self._active_browser()
        if b:
            b.refresh()

    def toggle_hidden(self, show: bool):
        b = self._active_browser()
        if b:
            b.toggle_hidden(show)

    def _show_info(self, path: str):
        b = self._active_browser()
        if b:
            b._show_info(path)

    # ── tab navigation ───────────────────────────────────────────────────────

    def next_tab(self):
        n = self._tabs.count()
        if n > 1:
            self._tabs.setCurrentIndex((self._tabs.currentIndex() + 1) % n)

    def prev_tab(self):
        n = self._tabs.count()
        if n > 1:
            self._tabs.setCurrentIndex((self._tabs.currentIndex() - 1) % n)

    def close_current_tab(self):
        self._close_tab(self._tabs.currentIndex())
