"""Main file browser pane."""
import fnmatch
import hashlib
import os
import shlex
import sys
from pathlib import Path

from PyQt6.QtCore import (
    Qt, QDir, QModelIndex, pyqtSignal, QPoint,
    QSortFilterProxyModel, QTimer,
)
from PyQt6.QtGui import QFileSystemModel, QColor, QKeyEvent
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QListView, QTableView,
    QAbstractItemView, QHeaderView, QStackedWidget, QFrame,
    QMenu, QLineEdit, QApplication, QStyledItemDelegate, QMessageBox,
)

from core import fs


# ── proxy: keeps directories visible while filtering ──────────────────────────

class _FileProxy(QSortFilterProxyModel):
    def filterAcceptsRow(self, row: int, parent: QModelIndex) -> bool:
        if not self.filterRegularExpression().pattern():
            return True
        idx = self.sourceModel().index(row, 0, parent)
        if self.sourceModel().isDir(idx):
            return True
        return super().filterAcceptsRow(row, parent)


# ── delegate: gitignore dimming + size heatmap ────────────────────────────────

class _BrowserDelegate(QStyledItemDelegate):
    def __init__(self, model, proxy, parent=None):
        super().__init__(parent)
        self._m = model
        self._p = proxy
        self._ignored: set[str] = set()
        self._max_size: int = 1

    def set_ignored(self, names: set[str]):
        self._ignored = names

    def set_max_size(self, sz: int):
        self._max_size = max(sz, 1)

    def _name_for(self, index: QModelIndex) -> str:
        name_idx = index.sibling(index.row(), 0)
        return self._m.fileName(self._p.mapToSource(name_idx))

    def paint(self, painter, option, index):
        name = self._name_for(index)

        # gitignore dimming (all columns of matching rows)
        if name in self._ignored:
            painter.save()
            painter.setOpacity(0.32)
            super().paint(painter, option, index)
            painter.restore()
            return

        # size heatmap — detail view size column only
        if index.column() == 1:
            src = self._p.mapToSource(index)
            fi = self._m.fileInfo(src)
            if not fi.isDir() and fi.size() > 0:
                ratio = fi.size() / self._max_size
                if ratio < 0.5:
                    r = int(ratio * 2 * 220)
                    g = 185
                else:
                    r = 220
                    g = max(0, int((1.0 - ratio) * 2 * 185))
                painter.save()
                painter.fillRect(option.rect, QColor(r, g, 50, 55))
                painter.restore()

        super().paint(painter, option, index)


# ── views that forward typed chars and report context menus ───────────────────

class _ContextMixin:
    _fm_browser: "FileBrowser" = None

    def contextMenuEvent(self, event):
        self._fm_browser._show_context_menu(event.globalPos())


class _IconView(_ContextMixin, QListView):
    key_typed = pyqtSignal(str)

    def keyPressEvent(self, e: QKeyEvent):
        key = e.key()
        mods = e.modifiers()
        no_ctrl_meta = not (
            mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier)
        )
        if key == Qt.Key.Key_Escape:
            self.key_typed.emit("\x1b")
            return
        text = e.text()
        if text and text.isprintable() and no_ctrl_meta:
            self.key_typed.emit(text)
            return
        super().keyPressEvent(e)


class _DetailView(_ContextMixin, QTableView):
    key_typed = pyqtSignal(str)

    def keyPressEvent(self, e: QKeyEvent):
        key = e.key()
        mods = e.modifiers()
        no_ctrl_meta = not (
            mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier)
        )
        if key == Qt.Key.Key_Escape:
            self.key_typed.emit("\x1b")
            return
        text = e.text()
        if text and text.isprintable() and no_ctrl_meta:
            self.key_typed.emit(text)
            return
        super().keyPressEvent(e)


# ── main browser widget ────────────────────────────────────────────────────────

class FileBrowser(QWidget):
    navigated            = pyqtSignal(str)
    selection_changed    = pyqtSignal(list)
    status_message       = pyqtSignal(str)
    request_bulk_rename  = pyqtSignal(list)   # list of paths

    request_copy             = pyqtSignal()
    request_cut              = pyqtSignal()
    request_paste            = pyqtSignal()
    request_delete           = pyqtSignal()
    request_rename           = pyqtSignal()
    request_new_folder       = pyqtSignal()
    request_new_file         = pyqtSignal()
    request_open_terminal    = pyqtSignal()
    request_open_in_new_tab  = pyqtSignal(str)
    request_paste_into       = pyqtSignal(str)   # folder to paste into

    def __init__(self, parent=None):
        super().__init__(parent)
        self._history: list[str] = []
        self._history_pos: int = -1
        self._current_path: str = str(Path.home())
        self._listing_retry = QTimer(self)
        self._listing_retry.setSingleShot(True)
        self._listing_retry.timeout.connect(self._retry_listing_if_empty)

        self._model = QFileSystemModel()
        self._model.setOption(
            QFileSystemModel.Option.DontUseCustomDirectoryIcons, True
        )
        self._model.setRootPath("/")
        self._model.setFilter(
            QDir.Filter.AllDirs | QDir.Filter.Files | QDir.Filter.NoDotAndDotDot
        )
        self._model.directoryLoaded.connect(self._on_directory_loaded)

        self._proxy = _FileProxy(self)
        self._proxy.setSourceModel(self._model)
        self._proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._proxy.setFilterKeyColumn(0)

        self._delegate = _BrowserDelegate(self._model, self._proxy, self)

        # ── filter bar ───────────────────────────────────────────────────────
        self._filter_bar = QLineEdit()
        self._filter_bar.setPlaceholderText("  Filter… (Esc to clear)")
        self._filter_bar.setObjectName("filterBar")
        self._filter_bar.textChanged.connect(self._apply_filter)
        self._filter_bar.returnPressed.connect(self._filter_bar_confirm)
        self._filter_bar.hide()

        # ── icon view ────────────────────────────────────────────────────────
        self._icon_view = _IconView()
        self._icon_view._fm_browser = self
        self._icon_view.setModel(self._proxy)
        self._icon_view.setItemDelegate(self._delegate)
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
        self._icon_view.key_typed.connect(self._on_key_typed)

        # ── detail view ──────────────────────────────────────────────────────
        self._detail_view = _DetailView()
        self._detail_view._fm_browser = self
        self._detail_view.setModel(self._proxy)
        self._detail_view.setItemDelegate(self._delegate)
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
        self._detail_view.key_typed.connect(self._on_key_typed)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._icon_view)    # 0
        self._stack.addWidget(self._detail_view)  # 1

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._filter_bar)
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
            src = self._proxy.mapToSource(idx)
            col0 = self._model.index(src.row(), 0, src.parent())
            paths.append(self._model.filePath(col0))
        return list(dict.fromkeys(paths))

    def refresh(self):
        self._set_root_index()
        self._update_gitignore()
        self._update_max_size()

    def toggle_hidden(self, show: bool):
        filters = QDir.Filter.AllDirs | QDir.Filter.Files | QDir.Filter.NoDotAndDotDot
        if show:
            filters |= QDir.Filter.Hidden
        self._model.setFilter(filters)

    def show_filter(self):
        self._filter_bar.show()
        self._filter_bar.setFocus()
        self._filter_bar.selectAll()

    # ── filter ───────────────────────────────────────────────────────────────

    def _apply_filter(self, text: str):
        self._proxy.setFilterFixedString(text)

    def _filter_bar_confirm(self):
        """Enter in filter bar → return focus to view."""
        self._active_view().setFocus()

    def _on_key_typed(self, text: str):
        if text == "\x1b":
            self._filter_bar.clear()
            self._filter_bar.hide()
            self._active_view().setFocus()
            return
        if not self._filter_bar.isVisible():
            self._filter_bar.clear()
            self._filter_bar.show()
        self._filter_bar.setText(self._filter_bar.text() + text)
        self._filter_bar.setFocus()
        self._filter_bar.setCursorPosition(len(self._filter_bar.text()))

    # ── gitignore + heatmap updates ──────────────────────────────────────────

    def _update_gitignore(self):
        gitignore = Path(self._current_path) / ".gitignore"
        ignored: set[str] = set()
        if gitignore.exists():
            try:
                for line in gitignore.read_text(errors="ignore").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    pat = line.rstrip("/")
                    try:
                        for fname in os.listdir(self._current_path):
                            if fnmatch.fnmatch(fname, pat):
                                ignored.add(fname)
                    except OSError:
                        pass
            except Exception:
                pass
        self._delegate.set_ignored(ignored)

    def _update_max_size(self):
        max_size = 1
        try:
            for entry in os.scandir(self._current_path):
                if entry.is_file(follow_symlinks=False):
                    try:
                        max_size = max(max_size, entry.stat().st_size)
                    except OSError:
                        pass
        except OSError:
            pass
        self._delegate.set_max_size(max_size)

    # ── context menu ─────────────────────────────────────────────────────────

    def _show_context_menu(self, global_pos: QPoint):
        menu = QMenu(self)
        menu.setObjectName("contextMenu")
        self._show_context_menu_into(menu)
        menu.exec(global_pos)

    def _show_context_menu_into(self, menu: QMenu):
        sel = self.selected_paths()
        if sel:
            self._build_file_menu(menu, sel)
        else:
            self._build_empty_menu(menu)

    def _build_file_menu(self, menu: QMenu, sel: list[str]):
        single = len(sel) == 1
        is_dir = single and Path(sel[0]).is_dir()

        if single:
            a = menu.addAction("Open")
            a.triggered.connect(lambda: fs.open_file(sel[0]))
            if is_dir:
                a2 = menu.addAction("Open in New Tab")
                a2.triggered.connect(lambda: self.request_open_in_new_tab.emit(sel[0]))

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

            # Open in editor
            editor = os.environ.get("VISUAL") or os.environ.get("EDITOR", "")
            label = f"Open in Editor ({editor})" if editor else "Open in Editor"
            menu.addAction(label, lambda: self._open_in_editor(sel[0]))

        menu.addSeparator()

        menu.addAction("Copy",  self.request_copy)
        menu.addAction("Cut",   self.request_cut)
        menu.addAction("Paste", self.request_paste)
        if is_dir:
            menu.addAction("Paste Into Folder",
                           lambda: self.request_paste_into.emit(sel[0]))

        menu.addSeparator()

        if single:
            menu.addAction("Rename  F2", self.request_rename)
        if len(sel) >= 2:
            menu.addAction("Bulk Rename…",
                           lambda: self.request_bulk_rename.emit(sel))
        menu.addAction("Move to Trash  Del", self.request_delete)

        menu.addSeparator()

        if sel:
            menu.addAction("Compress…", lambda: self._compress(sel))
        if single and sel[0].endswith(".zip"):
            menu.addAction("Extract Here", lambda: self._extract(sel[0]))

        # Checksum (single file only)
        if single and not is_dir:
            menu.addSeparator()
            cs_menu = menu.addMenu("Copy Checksum")
            for algo, label in [("md5", "MD5"), ("sha1", "SHA-1"), ("sha256", "SHA-256")]:
                cs_menu.addAction(label,
                                  lambda checked=False, a=algo, f=sel[0]:
                                  self._copy_checksum(f, a))

        menu.addSeparator()

        if single:
            menu.addAction("Reveal in Finder",
                           lambda: fs.reveal_in_finder(sel[0]))
            term_path = sel[0] if is_dir else self._current_path
            menu.addAction("Open in Terminal",
                           lambda p=term_path: fs.open_in_terminal(p))
            menu.addAction("Get Info", lambda: self._show_info(sel[0]))

    def _build_empty_menu(self, menu: QMenu):
        menu.addAction("New Folder  Ctrl+Shift+N", self.request_new_folder)
        menu.addAction("New File",                 self.request_new_file)
        menu.addSeparator()
        menu.addAction("Paste", self.request_paste)
        menu.addSeparator()
        menu.addAction("Open in Terminal", self.request_open_terminal)
        menu.addSeparator()
        sort_menu = menu.addMenu("Sort By")
        for label, col in [("Name", 0), ("Size", 1), ("Type", 2), ("Date Modified", 3)]:
            sort_menu.addAction(label).triggered.connect(
                lambda checked, c=col:
                self._detail_view.sortByColumn(c, Qt.SortOrder.AscendingOrder)
            )

    # ── context menu helpers ─────────────────────────────────────────────────

    def _open_in_editor(self, path: str):
        editor = os.environ.get("VISUAL") or os.environ.get("EDITOR", "")
        if not editor:
            QMessageBox.information(
                self, "No editor set",
                "Set the $VISUAL or $EDITOR environment variable to your preferred editor."
            )
            return
        terminal_editors = {"vim", "vi", "nvim", "nano", "emacs", "micro", "pico", "hx"}
        name = Path(editor).name.lower()
        if name in terminal_editors:
            import subprocess
            script = (
                f'tell application "Terminal" to do script '
                f'"{editor} {shlex.quote(path)}"'
            )
            subprocess.Popen(["osascript", "-e", script])
        else:
            import subprocess
            subprocess.Popen([editor, path])

    def _copy_checksum(self, path: str, algo: str):
        try:
            h = hashlib.new(algo)
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(65536), b""):
                    h.update(chunk)
            digest = h.hexdigest()
            QApplication.clipboard().setText(digest)
            self.status_message.emit(
                f"{algo.upper()}: {digest[:16]}… (copied)"
            )
        except Exception as e:
            QMessageBox.warning(self, "Checksum error", str(e))

    def _compress(self, paths: list[str]):
        try:
            fs.compress(paths, self._current_path)
            self.refresh()
        except Exception as e:
            QMessageBox.warning(self, "Compress error", str(e))

    def _extract(self, zip_path: str):
        try:
            fs.extract(zip_path, self._current_path)
            self.refresh()
        except Exception as e:
            QMessageBox.warning(self, "Extract error", str(e))

    def _open_with_dialog(self, path: str):
        from PyQt6.QtWidgets import QFileDialog
        app_path, _ = QFileDialog.getOpenFileName(
            self, "Choose Application", "/Applications", "Applications (*.app)"
        )
        if app_path:
            import subprocess
            subprocess.Popen(["open", "-a", app_path, path])

    def _show_info(self, path: str):
        import stat, datetime
        p = Path(path)
        try:
            st = p.stat()
            size = fs.human_size(st.st_size)
            mtime = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
            perms = stat.filemode(st.st_mode)
            info = (
                f"Name:     {p.name}\n"
                f"Path:     {p}\n"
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
        try:
            self._current_path = os.path.realpath(str(p))
        except OSError:
            self._current_path = str(p)
        self._set_root_index()
        self._schedule_listing_retry()
        # The old folder's selection must not follow us into the new one.
        self._icon_view.clearSelection()
        self._detail_view.clearSelection()

        self._update_gitignore()
        self._update_max_size()

        # Clear filter on navigation
        if self._filter_bar.text():
            self._filter_bar.clear()
            self._filter_bar.hide()

        if add_history:
            self._history = self._history[: self._history_pos + 1]
            self._history.append(self._current_path)
            self._history_pos = len(self._history) - 1

        self.navigated.emit(self._current_path)

    def _on_activated(self, index: QModelIndex):
        src = self._proxy.mapToSource(index)
        path = self._model.filePath(src)
        if Path(path).is_dir():
            self._navigate_to(path, add_history=True)
        else:
            fs.open_file(path)

    def _on_selection(self):
        self.selection_changed.emit(self.selected_paths())

    def _active_view(self):
        return self._icon_view if self._stack.currentIndex() == 0 else self._detail_view

    def _set_root_index(self):
        """Point views at current path; setRootPath ensures removable volumes load."""
        src_idx = self._model.setRootPath(self._current_path)
        while self._model.canFetchMore(src_idx):
            self._model.fetchMore(src_idx)
        proxy_idx = self._proxy.mapFromSource(src_idx)
        self._icon_view.setRootIndex(proxy_idx)
        self._detail_view.setRootIndex(proxy_idx)
        self._icon_view.scheduleDelayedItemsLayout()
        self._detail_view.viewport().update()

    def _on_directory_loaded(self, path: str):
        if self._same_path(path, self._current_path):
            self._set_root_index()
            self._update_gitignore()
            self._update_max_size()

    def _schedule_listing_retry(self):
        self._listing_retry.start(400)

    def _retry_listing_if_empty(self):
        if self._model.rowCount(self._model.index(self._current_path)) > 0:
            return
        try:
            has_entries = any(os.scandir(self._current_path))
        except OSError:
            return
        if not has_entries:
            return
        # QFileSystemModel can lag on removable volumes — force a rescan.
        self._model.setRootPath("")
        self._set_root_index()
        self._listing_retry.start(1200)

    @staticmethod
    def _same_path(a: str, b: str) -> bool:
        a = os.path.normpath(a)
        b = os.path.normpath(b)
        if sys.platform == "darwin":
            return a.lower() == b.lower()
        return a == b
