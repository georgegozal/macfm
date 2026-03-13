"""Main file browser pane — list/icon view using QFileSystemModel."""
import os
from pathlib import Path

from PyQt6.QtCore import (
    Qt, QDir, QModelIndex, QSortFilterProxyModel, pyqtSignal
)
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QListView, QTableView,
    QAbstractItemView, QHeaderView, QStackedWidget, QFrame
)
from PyQt6.QtGui import QFileSystemModel


class FileBrowser(QWidget):
    """Dual-view (list icons / table details) file browser."""

    navigated = pyqtSignal(str)          # directory changed
    selection_changed = pyqtSignal(list) # list of selected paths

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

        # --- icon view ---
        self._icon_view = QListView()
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

        # --- detail view ---
        self._detail_view = QTableView()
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
        self._detail_view.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._detail_view.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._detail_view.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._detail_view.activated.connect(self._on_activated)
        self._detail_view.selectionModel().selectionChanged.connect(self._on_selection)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._icon_view)   # index 0
        self._stack.addWidget(self._detail_view) # index 1

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._stack)

        self._navigate_to(self._current_path, add_history=True)

    # ── public API ──────────────────────────────────────────────────────────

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
            # QTableView emits per-column; deduplicate by row
            if self._stack.currentIndex() == 1 and idx.column() != 0:
                continue
            src_idx = self._model.index(idx.row(), 0, idx.parent())
            paths.append(self._model.filePath(src_idx))
        return list(dict.fromkeys(paths))  # preserve order, deduplicate

    def refresh(self):
        self._model.setRootPath(self._current_path)

    def toggle_hidden(self, show: bool):
        filters = QDir.Filter.AllDirs | QDir.Filter.Files | QDir.Filter.NoDotAndDotDot
        if show:
            filters |= QDir.Filter.Hidden
        self._model.setFilter(filters)

    # ── internals ───────────────────────────────────────────────────────────

    def _navigate_to(self, path: str, add_history: bool):
        p = Path(path)
        if not p.is_dir():
            return
        self._current_path = str(p)
        idx = self._model.index(self._current_path)
        self._icon_view.setRootIndex(idx)
        self._detail_view.setRootIndex(idx)

        if add_history:
            # truncate forward history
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
            from core.fs import open_file
            open_file(path)

    def _on_selection(self):
        self.selection_changed.emit(self.selected_paths())

    def _active_view(self):
        return self._icon_view if self._stack.currentIndex() == 0 else self._detail_view
