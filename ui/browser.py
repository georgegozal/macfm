"""Main file browser pane — list/icon view using QFileSystemModel + context menus."""
from pathlib import Path

from PyQt6.QtCore import Qt, QDir, QModelIndex, pyqtSignal, QPoint
from PyQt6.QtGui import QFileSystemModel, QAction
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QListView, QTableView,
    QAbstractItemView, QHeaderView, QStackedWidget, QFrame,
    QMenu
)

from core import fs


class _ContextMixin:
    """Mixin that adds context menu to QListView / QTableView."""

    # these are set by FileBrowser after construction
    _fm_browser: "FileBrowser" = None

    def contextMenuEvent(self, event):
        self._fm_browser._show_context_menu(event.globalPos())


class _IconView(_ContextMixin, QListView):
    pass


class _DetailView(_ContextMixin, QTableView):
    pass


class FileBrowser(QWidget):
    navigated         = pyqtSignal(str)
    selection_changed = pyqtSignal(list)

    # signals used by MainWindow to implement clipboard ops
    request_copy   = pyqtSignal()
    request_cut    = pyqtSignal()
    request_paste  = pyqtSignal()
    request_delete = pyqtSignal()
    request_rename = pyqtSignal()
    request_new_folder = pyqtSignal()
    request_new_file         = pyqtSignal()
    request_open_terminal    = pyqtSignal()
    request_open_in_new_tab  = pyqtSignal(str)   # path to open

    def __init__(self, parent=None):
        super().__init__(parent)
        self._history: list[str] = []
        self._history_pos: int = -1
        self._current_path: str = str(Path.home())

        self._model = QFileSystemModel()
        self._model.setRootPath("/")
        self._model.setFilter(
            QDir.Filter.AllDirs | QDir.Filter.Files | QDir.Filter.NoDotAndDotDot
        )

        # ── icon view ────────────────────────────────────────────────────────
        self._icon_view = _IconView()
        self._icon_view._fm_browser = self
        self._icon_view.setModel(self._model)
        self._icon_view.setViewMode(QListView.ViewMode.IconMode)
        self._icon_view.setIconSize(self._icon_view.iconSize().__class__(64, 64))
        self._icon_view.setGridSize(self._icon_view.gridSize().__class__(90, 80))
        self._icon_view.setUniformItemSizes(True)
        self._icon_view.setResizeMode(QListView.ResizeMode.Adjust)
        self._icon_view.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self._icon_view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._icon_view.setFrameShape(QFrame.Shape.NoFrame)
        self._icon_view.activated.connect(self._on_activated)
        self._icon_view.selectionModel().selectionChanged.connect(self._on_selection)

        # ── detail view ──────────────────────────────────────────────────────
        self._detail_view = _DetailView()
        self._detail_view._fm_browser = self
        self._detail_view.setModel(self._model)
        self._detail_view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._detail_view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._detail_view.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self._detail_view.setSortingEnabled(True)
        self._detail_view.setShowGrid(False)
        self._detail_view.setAlternatingRowColors(True)
        self._detail_view.setFrameShape(QFrame.Shape.NoFrame)
        self._detail_view.verticalHeader().hide()
        self._detail_view.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in (1, 2, 3):
            self._detail_view.horizontalHeader().setSectionResizeMode(
                col, QHeaderView.ResizeMode.ResizeToContents
            )
        self._detail_view.activated.connect(self._on_activated)
        self._detail_view.selectionModel().selectionChanged.connect(self._on_selection)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._icon_view)    # 0
        self._stack.addWidget(self._detail_view)  # 1

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._stack)

        self._navigate_to(self._current_path, add_history=True)

    # ── public API ───────────────────────────────────────────────────────────

    def navigate(self, path: str):
        self._navigate_to(path, add_history=True)

    def go_back(self):
        if self._history_pos > 0:
            self._history_pos -= 1
            self._navigate_to(self._history[self._history_pos], add_history=False)

    def go_forward(self):
        if self._history_pos < len(self._history) - 1:
            self._history_pos += 1
            self._navigate_to(self._history[self._history_pos], add_history=False)

    def go_up(self):
        parent = str(Path(self._current_path).parent)
        if parent != self._current_path:
            self._navigate_to(parent, add_history=True)

    def current_path(self) -> str:
        return self._current_path

    def can_go_back(self) -> bool:
        return self._history_pos > 0

    def can_go_forward(self) -> bool:
        return self._history_pos < len(self._history) - 1

    def set_icon_view(self):
        self._stack.setCurrentIndex(0)

    def set_detail_view(self):
        self._stack.setCurrentIndex(1)

    def selected_paths(self) -> list[str]:
        view = self._active_view()
        paths = []
        for idx in view.selectionModel().selectedIndexes():
            if self._stack.currentIndex() == 1 and idx.column() != 0:
                continue
            src_idx = self._model.index(idx.row(), 0, idx.parent())
            paths.append(self._model.filePath(src_idx))
        return list(dict.fromkeys(paths))

    def refresh(self):
        idx = self._model.index(self._current_path)
        self._icon_view.setRootIndex(idx)
        self._detail_view.setRootIndex(idx)

    def toggle_hidden(self, show: bool):
        filters = QDir.Filter.AllDirs | QDir.Filter.Files | QDir.Filter.NoDotAndDotDot
        if show:
            filters |= QDir.Filter.Hidden
        self._model.setFilter(filters)

    # ── context menu ─────────────────────────────────────────────────────────

    def _show_context_menu(self, global_pos: QPoint):
        sel = self.selected_paths()
        menu = QMenu(self)
        menu.setObjectName("contextMenu")

        if sel:
            self._build_file_menu(menu, sel)
        else:
            self._build_empty_menu(menu)

        menu.exec(global_pos)

    def _build_file_menu(self, menu: QMenu, sel: list[str]):
        single = len(sel) == 1
        is_dir = single and Path(sel[0]).is_dir()

        # Open
        if single:
            a = menu.addAction("Open")
            a.triggered.connect(lambda: fs.open_file(sel[0]))
            if is_dir:
                a2 = menu.addAction("Open in New Tab")
                a2.triggered.connect(lambda: self.request_open_in_new_tab.emit(sel[0]))

            # Open With submenu
            ow_menu = menu.addMenu("Open With")
            apps = fs.get_open_with_apps(sel[0])
            for app_name, app_path in apps:
                act = ow_menu.addAction(app_name)
                act.triggered.connect(
                    lambda checked, p=app_path, f=sel[0]:
                    __import__("subprocess").Popen(["open", "-a", p, f])
                )
            ow_menu.addSeparator()
            other = ow_menu.addAction("Other…")
            other.triggered.connect(lambda: self._open_with_dialog(sel[0]))
            if not apps:
                ow_menu.setEnabled(bool(apps) or True)

        menu.addSeparator()

        # Clipboard
        menu.addAction("Copy",   self.request_copy)
        menu.addAction("Cut",    self.request_cut)
        pa = menu.addAction("Paste", self.request_paste)

        menu.addSeparator()

        # File ops
        if single:
            menu.addAction("Rename  F2", self.request_rename)
        menu.addAction("Move to Trash  Del", self.request_delete)

        menu.addSeparator()

        # Archive
        if sel:
            menu.addAction("Compress…", lambda: self._compress(sel))
        single_zip = single and sel[0].endswith(".zip")
        if single_zip:
            menu.addAction("Extract Here", lambda: self._extract(sel[0]))

        menu.addSeparator()

        # Reveal / Terminal
        if single:
            menu.addAction("Reveal in Finder",
                           lambda: fs.reveal_in_finder(sel[0]))
            # For dirs: open that dir; for files: open the parent (current) dir
            term_path = sel[0] if is_dir else self._current_path
            menu.addAction("Open in Terminal",
                           lambda p=term_path: fs.open_in_terminal(p))

        # Get Info / Properties
        if single:
            menu.addAction("Get Info", lambda: self._show_info(sel[0]))

    def _build_empty_menu(self, menu: QMenu):
        menu.addAction("New Folder  Ctrl+Shift+N", self.request_new_folder)
        menu.addAction("New File",                 self.request_new_file)
        menu.addSeparator()
        pa = menu.addAction("Paste", self.request_paste)
        menu.addSeparator()
        menu.addAction("Open in Terminal", self.request_open_terminal)
        menu.addSeparator()

        # Sort by submenu
        sort_menu = menu.addMenu("Sort By")
        for label, col in [("Name", 0), ("Size", 1), ("Type", 2), ("Date Modified", 3)]:
            act = sort_menu.addAction(label)
            act.triggered.connect(
                lambda checked, c=col:
                self._detail_view.sortByColumn(c, Qt.SortOrder.AscendingOrder)
            )

    # ── context menu helpers ─────────────────────────────────────────────────

    def _compress(self, paths: list[str]):
        from PyQt6.QtWidgets import QMessageBox
        try:
            zip_path = fs.compress(paths, self._current_path)
            self.refresh()
        except Exception as e:
            QMessageBox.warning(self, "Compress error", str(e))

    def _extract(self, zip_path: str):
        from PyQt6.QtWidgets import QMessageBox
        try:
            fs.extract(zip_path, self._current_path)
            self.refresh()
        except Exception as e:
            QMessageBox.warning(self, "Extract error", str(e))

    def _open_with_dialog(self, path: str):
        from PyQt6.QtWidgets import QFileDialog
        app_path, _ = QFileDialog.getOpenFileName(
            self, "Choose Application",
            "/Applications",
            "Applications (*.app)"
        )
        if app_path:
            import subprocess
            subprocess.Popen(["open", "-a", app_path, path])

    def _show_info(self, path: str):
        from PyQt6.QtWidgets import QMessageBox
        import os, stat, datetime
        p = Path(path)
        try:
            st = p.stat()
            size = fs.human_size(st.st_size)
            mtime = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
            perms = stat.filemode(st.st_mode)
            info = (
                f"Name:     {p.name}\n"
                f"Path:     {str(p)}\n"
                f"Size:     {size}\n"
                f"Modified: {mtime}\n"
                f"Perms:    {perms}"
            )
        except Exception as e:
            info = str(e)
        QMessageBox.information(self, f"Info — {p.name}", info)

    # ── internals ────────────────────────────────────────────────────────────

    def _navigate_to(self, path: str, add_history: bool):
        p = Path(path)
        if not p.is_dir():
            return
        self._current_path = str(p)
        idx = self._model.index(self._current_path)
        self._icon_view.setRootIndex(idx)
        self._detail_view.setRootIndex(idx)

        if add_history:
            self._history = self._history[: self._history_pos + 1]
            self._history.append(self._current_path)
            self._history_pos = len(self._history) - 1

        self.navigated.emit(self._current_path)

    def _on_activated(self, index: QModelIndex):
        path = self._model.filePath(index)
        p = Path(path)
        if p.is_dir():
            self._navigate_to(path, add_history=True)
        else:
            fs.open_file(path)

    def _on_selection(self):
        self.selection_changed.emit(self.selected_paths())

    def _active_view(self):
        return self._icon_view if self._stack.currentIndex() == 0 else self._detail_view
